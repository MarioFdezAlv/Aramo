//! Experimental bounded DNS-over-HTTPS to a fixed authenticated resolver.
//! No caller-selected resolver, proxies, redirects or downgrade to plaintext.
use hickory_proto::{
    op::{Message, MessageType, OpCode, Query, ResponseCode},
    rr::{Name, RData, RecordType},
};
use std::time::{Duration, Instant};

const MAX_WIRE: usize = 65535;
const MAX_RECORDS: usize = 32;

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    InvalidName,
    Budget,
    Timeout,
    Network,
    Malformed,
    TooLarge,
    Resolver,
    ServFail,
}

#[derive(Debug)]
pub struct Answer {
    pub records: Vec<String>,
    /// Trusted only because the fixed resolver is reached over verified TLS.
    pub authenticated: bool,
    pub nxdomain: bool,
}

pub struct Resolver {
    client: reqwest::Client,
    started: Instant,
    queries_left: u8,
}

fn query(name: &str, kind: RecordType) -> Result<Message, Error> {
    if name.is_empty()
        || name.len() > 253
        || name
            .bytes()
            .any(|b| !(b.is_ascii_alphanumeric() || matches!(b, b'.' | b'-' | b'_')))
    {
        return Err(Error::InvalidName);
    }
    let mut name = Name::from_ascii(name).map_err(|_| Error::InvalidName)?;
    name.set_fqdn(true);
    let mut message = Message::new();
    message
        .set_message_type(MessageType::Query)
        .set_op_code(OpCode::Query)
        .set_recursion_desired(true);
    message.add_query(Query::query(name, kind));
    message
        .extensions_mut()
        .get_or_insert_with(Default::default)
        .set_dnssec_ok(true);
    Ok(message)
}

fn parse(query: &Message, bytes: &[u8]) -> Result<Answer, Error> {
    if bytes.len() > MAX_WIRE {
        return Err(Error::TooLarge);
    }
    let answer = Message::from_vec(bytes).map_err(|_| Error::Malformed)?;
    if answer.message_type() != MessageType::Response
        || answer.id() != query.id()
        || answer.op_code() != OpCode::Query
        || answer.queries() != query.queries()
        || answer.truncated()
    {
        return Err(Error::Malformed);
    }
    let negative = answer.response_code() == ResponseCode::NXDomain;
    if answer.response_code() == ResponseCode::ServFail {
        return Err(Error::ServFail);
    }
    if !matches!(
        answer.response_code(),
        ResponseCode::NoError | ResponseCode::NXDomain
    ) {
        return Err(Error::Resolver);
    }
    let question = &query.queries()[0];
    let mut owner = question.name().clone();
    let mut seen = vec![owner.clone()];
    for _ in 0..8 {
        let aliases: Vec<_> = answer
            .answers()
            .iter()
            .filter(|r| r.name() == &owner)
            .filter_map(|r| {
                if let RData::CNAME(name) = r.data() {
                    Some(name.0.clone())
                } else {
                    None
                }
            })
            .collect();
        if aliases.is_empty() {
            break;
        }
        if aliases.len() != 1 || seen.contains(&aliases[0]) {
            return Err(Error::Malformed);
        }
        owner = aliases[0].clone();
        seen.push(owner.clone());
    }
    if answer
        .answers()
        .iter()
        .any(|r| r.name() == &owner && matches!(r.data(), RData::CNAME(_)))
    {
        return Err(Error::Malformed);
    }
    let mut records = Vec::new();
    for record in answer
        .answers()
        .iter()
        .filter(|r| r.name() == &owner && r.record_type() == question.query_type())
    {
        if negative {
            return Err(Error::Malformed);
        }
        if records.len() == MAX_RECORDS {
            return Err(Error::TooLarge);
        }
        let value = match record.data() {
            RData::TXT(text) => {
                let bytes: Vec<u8> = text
                    .txt_data()
                    .iter()
                    .flat_map(|part| part.iter().copied())
                    .collect();
                String::from_utf8_lossy(&bytes).into_owned()
            }
            data => data.to_string(),
        };
        records.push(value.chars().take(4096).collect());
    }
    Ok(Answer {
        records,
        authenticated: answer.authentic_data(),
        nxdomain: negative,
    })
}

impl Resolver {
    pub(crate) fn remaining(&self) -> Duration {
        Duration::from_secs(35).saturating_sub(self.started.elapsed())
    }

    pub fn new() -> Result<Self, Error> {
        Ok(Self {
            client: reqwest::Client::builder()
                .no_proxy()
                .redirect(reqwest::redirect::Policy::none())
                .timeout(Duration::from_secs(3))
                .build()
                .map_err(|_| Error::Network)?,
            started: Instant::now(),
            queries_left: 60,
        })
    }

    pub async fn records(&mut self, name: &str, kind: RecordType) -> Result<Answer, Error> {
        let query = query(name, kind)?;
        if self.queries_left == 0 {
            return Err(Error::Budget);
        }
        self.queries_left -= 1;
        let remaining = Duration::from_secs(35).saturating_sub(self.started.elapsed());
        if remaining.is_zero() {
            return Err(Error::Timeout);
        }
        let wire = query.to_vec().map_err(|_| Error::Malformed)?;
        tokio::time::timeout(remaining.min(Duration::from_secs(3)), async {
            let mut response = self
                .client
                .post("https://1.1.1.1/dns-query")
                .header("Content-Type", "application/dns-message")
                .header("Accept", "application/dns-message")
                .body(wire)
                .send()
                .await
                .map_err(|_| Error::Network)?;
            if response.status() != reqwest::StatusCode::OK {
                return Err(Error::Resolver);
            }
            if response
                .headers()
                .get("content-type")
                .and_then(|v| v.to_str().ok())
                .map(|s| s.split(';').next().unwrap_or("").trim())
                != Some("application/dns-message")
            {
                return Err(Error::Malformed);
            }
            let mut bytes = Vec::new();
            while let Some(chunk) = response.chunk().await.map_err(|_| Error::Network)? {
                if chunk.len() > MAX_WIRE - bytes.len() {
                    return Err(Error::TooLarge);
                }
                bytes.extend_from_slice(&chunk);
            }
            parse(&query, &bytes)
        })
        .await
        .map_err(|_| Error::Timeout)?
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use hickory_proto::rr::{
        Record,
        rdata::{A, TXT},
    };
    fn response(query: &Message) -> Message {
        let mut answer = query.clone();
        answer.set_message_type(MessageType::Response);
        answer
    }
    #[test]
    fn empty_is_not_failure_but_servfail_is() {
        let q = query("example.com", RecordType::A).unwrap();
        let mut a = response(&q);
        assert!(parse(&q, &a.to_vec().unwrap()).unwrap().records.is_empty());
        a.set_response_code(ResponseCode::NXDomain);
        assert!(parse(&q, &a.to_vec().unwrap()).unwrap().nxdomain);
        a.set_response_code(ResponseCode::ServFail);
        assert_eq!(
            parse(&q, &a.to_vec().unwrap()).unwrap_err(),
            Error::ServFail
        );
    }
    #[test]
    fn unrelated_records_are_not_accepted() {
        let q = query("example.com", RecordType::A).unwrap();
        let mut a = response(&q);
        a.add_answer(Record::from_rdata(
            Name::from_ascii("other.com").unwrap(),
            60,
            RData::A(A::new(1, 1, 1, 1)),
        ));
        assert!(parse(&q, &a.to_vec().unwrap()).unwrap().records.is_empty());
        a.set_id(1);
        assert_eq!(
            parse(&q, &a.to_vec().unwrap()).unwrap_err(),
            Error::Malformed
        );
    }
    #[test]
    fn txt_chunks_and_ad_flag() {
        let q = query("example.com", RecordType::TXT).unwrap();
        let mut a = response(&q);
        a.set_authentic_data(true);
        a.add_answer(Record::from_rdata(
            q.queries()[0].name().clone(),
            60,
            RData::TXT(TXT::new(vec!["v=spf1 ".into(), "-all".into()])),
        ));
        let result = parse(&q, &a.to_vec().unwrap()).unwrap();
        assert_eq!(result.records, ["v=spf1 -all"]);
        assert!(result.authenticated);
    }
    #[test]
    fn record_limit_and_wire_limit() {
        let q = query("example.com", RecordType::A).unwrap();
        let mut a = response(&q);
        for i in 0..33 {
            a.add_answer(Record::from_rdata(
                q.queries()[0].name().clone(),
                60,
                RData::A(A::new(1, 1, 1, i)),
            ));
        }
        assert_eq!(
            parse(&q, &a.to_vec().unwrap()).unwrap_err(),
            Error::TooLarge
        );
        assert_eq!(
            parse(&q, &vec![0; MAX_WIRE + 1]).unwrap_err(),
            Error::TooLarge
        );
    }
    #[test]
    fn rejects_wrong_question_truncation_and_malformed_wire() {
        let q = query("example.com", RecordType::A).unwrap();
        let other = query("other.example", RecordType::A).unwrap();
        assert_eq!(
            parse(&q, &response(&other).to_vec().unwrap()).unwrap_err(),
            Error::Malformed
        );
        let mut a = response(&q);
        a.set_truncated(true);
        assert_eq!(
            parse(&q, &a.to_vec().unwrap()).unwrap_err(),
            Error::Malformed
        );
        assert_eq!(parse(&q, &[0, 1, 2]).unwrap_err(), Error::Malformed);
    }

    #[test]
    fn cname_follows_only_bounded_answer_chain() {
        use hickory_proto::rr::rdata::CNAME;
        let q = query("example.com", RecordType::A).unwrap();
        let mut a = response(&q);
        let alias = Name::from_ascii("alias.example.com.").unwrap();
        a.add_answer(Record::from_rdata(
            q.queries()[0].name().clone(),
            60,
            RData::CNAME(CNAME(alias.clone())),
        ));
        a.add_answer(Record::from_rdata(
            alias.clone(),
            60,
            RData::A(A::new(1, 1, 1, 1)),
        ));
        assert_eq!(
            parse(&q, &a.to_vec().unwrap()).unwrap().records,
            ["1.1.1.1"]
        );
        a.add_answer(Record::from_rdata(
            alias,
            60,
            RData::CNAME(CNAME(q.queries()[0].name().clone())),
        ));
        assert_eq!(
            parse(&q, &a.to_vec().unwrap()).unwrap_err(),
            Error::Malformed
        );
    }

    #[tokio::test]
    async fn expired_deadline_and_invalid_names_do_not_send() {
        let mut resolver = Resolver::new().unwrap();
        resolver.started = Instant::now() - Duration::from_secs(36);
        assert_eq!(
            resolver
                .records("example.com", RecordType::A)
                .await
                .unwrap_err(),
            Error::Timeout
        );
        for name in [
            "",
            "https://example.com",
            "example.com/path",
            "example.com:53",
            "bad name",
        ] {
            assert_eq!(
                resolver.records(name, RecordType::A).await.unwrap_err(),
                Error::InvalidName
            );
        }
    }

    #[tokio::test]
    async fn exhausted_budget_does_not_send() {
        let mut resolver = Resolver::new().unwrap();
        resolver.queries_left = 0;
        assert_eq!(
            resolver
                .records("example.com", RecordType::A)
                .await
                .unwrap_err(),
            Error::Budget
        );
    }
}
