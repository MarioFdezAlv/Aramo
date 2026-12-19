//! Public-only experimental transport. No runtime switch permits private targets.
use reqwest::{Client, redirect::Policy};
use serde::Serialize;
use std::{
    net::{IpAddr, Ipv4Addr, Ipv6Addr, SocketAddr},
    time::{Duration, Instant},
};
use url::{Host, Url};

const MAX_BODY: usize = 65536;
const MAX_HEADERS: usize = 32768;

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    InvalidTarget,
    BlockedAddress,
    Dns,
    Timeout,
    Network,
    Headers,
    Redirects,
}
#[derive(Default)]
pub(crate) struct Body(Vec<u8>);
impl std::fmt::Debug for Body {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("<bounded body redacted>")
    }
}
impl Body {
    pub(crate) fn bytes(&self) -> &[u8] {
        &self.0
    }
}
#[derive(Debug, Serialize)]
pub struct Observation {
    pub schema_version: u8,
    pub status: u16,
    pub elapsed_ms: u64,
    pub redirects: usize,
    pub body_bytes: usize,
    pub truncated: bool,
    #[serde(skip)]
    pub(crate) body: Body,
    #[serde(skip)]
    pub(crate) header_findings: Vec<crate::findings::Finding>,
    #[serde(skip)]
    pub(crate) final_url: String,
    #[serde(skip)]
    pub(crate) chain: Vec<(String, u16)>,
    // Raw content, URLs, cookie values and headers are deliberately not serialized.
}

fn target(value: &str) -> Result<Url, Error> {
    if value.len() > 2048 {
        return Err(Error::InvalidTarget);
    }
    let url = Url::parse(value).map_err(|_| Error::InvalidTarget)?;
    if !matches!(url.scheme(), "http" | "https")
        || !url.username().is_empty()
        || url.password().is_some()
        || url.fragment().is_some()
        || url.port_or_known_default() != Some(if url.scheme() == "https" { 443 } else { 80 })
    {
        return Err(Error::InvalidTarget);
    }
    match url.host() {
        Some(Host::Domain(host)) if host.contains('.') && !host.ends_with('.') => {
            let suffix = host.rsplit('.').next().unwrap_or("");
            if ["local", "localhost", "internal", "test", "invalid", "onion"].contains(&suffix)
                || host.len() > 253
                || host.split('.').any(|label| {
                    label.is_empty()
                        || label.len() > 63
                        || label.starts_with('-')
                        || label.ends_with('-')
                        || !label
                            .bytes()
                            .all(|c| c.is_ascii_alphanumeric() || c == b'-')
                })
            {
                return Err(Error::InvalidTarget);
            }
        }
        _ => return Err(Error::InvalidTarget),
    }
    Ok(url)
}

pub(crate) fn public_v4(ip: Ipv4Addr) -> bool {
    let [a, b, c, _] = ip.octets();
    // Conservative special-use deny set. IPv6 is unsupported, not silently trusted.
    !(a == 0
        || a == 10
        || a == 127
        || a >= 224
        || (a == 100 && (64..=127).contains(&b))
        || (a == 169 && b == 254)
        || (a == 172 && (16..=31).contains(&b))
        || (a == 192 && (b == 0 || b == 168 || (b == 88 && c == 99)))
        || (a == 198 && (b == 18 || b == 19 || (b == 51 && c == 100)))
        || (a == 203 && b == 0 && c == 113))
}
pub(crate) fn public_v6(ip: Ipv6Addr) -> bool {
    let segments = ip.segments();
    // Conservative global-unicast allow range, excluding special/documentation/6to4.
    (segments[0] & 0xe000) == 0x2000
        && !(segments[0] == 0x2001 && (segments[1] < 0x0200 || segments[1] == 0x0db8))
        && segments[0] != 0x2002
        && !(segments[0] == 0x3fff && segments[1] < 0x1000)
}
fn validate_addresses(addresses: &[SocketAddr]) -> Result<SocketAddr, Error> {
    if addresses.is_empty() || addresses.len() > 32 {
        return Err(Error::Dns);
    }
    if addresses.iter().any(|a| match a.ip() {
        IpAddr::V4(ip) => !public_v4(ip),
        IpAddr::V6(ip) => !public_v6(ip),
    }) {
        return Err(Error::BlockedAddress);
    }
    // Keep egress IPv4-only, matching the existing scanner firewall. Public AAAA
    // no longer breaks ordinary dual-stack domains; any unsafe AAAA still blocks all.
    addresses
        .iter()
        .find(|a| a.is_ipv4())
        .copied()
        .ok_or(Error::BlockedAddress)
}

#[derive(Debug)]
struct Response {
    body: Body,
    header_findings: Vec<crate::findings::Finding>,
    status: u16,
    location: Option<String>,
    bytes: usize,
    truncated: bool,
}
// Private transport primitive. Only check() is public; tests can inject loopback here
// without an environment variable or feature that weakens production validation.
async fn pinned(url: &Url, address: SocketAddr) -> Result<Response, Error> {
    let host = url.host_str().ok_or(Error::InvalidTarget)?;
    let client = client_builder(host, address)
        .build()
        .map_err(|_| Error::Network)?;
    request(url, address, client).await
}
fn client_builder(host: &str, address: SocketAddr) -> reqwest::ClientBuilder {
    Client::builder()
        .no_proxy()
        .redirect(Policy::none())
        .resolve(host, address)
        .connect_timeout(Duration::from_secs(3))
        .timeout(Duration::from_secs(10))
        .pool_max_idle_per_host(0)
}
async fn request(url: &Url, address: SocketAddr, client: Client) -> Result<Response, Error> {
    let mut response = client
        .get(url.clone())
        .header("Accept-Encoding", "identity")
        .header(
            "User-Agent",
            "AramoEngine/0.1 (experimental low-impact checks)",
        )
        .send()
        .await
        .map_err(|_| Error::Network)?;
    if response.remote_addr().map(|a| a.ip()) != Some(address.ip()) {
        return Err(Error::BlockedAddress);
    }
    if response
        .headers()
        .iter()
        .map(|(k, v)| k.as_str().len() + v.as_bytes().len())
        .sum::<usize>()
        > MAX_HEADERS
    {
        return Err(Error::Headers);
    }
    let status = response.status().as_u16();
    // Only assessment inputs are retained; cookies and arbitrary headers never
    // enter findings or the serialized transport observation.
    let mut headers = std::collections::BTreeMap::new();
    for key in [
        "content-type",
        "strict-transport-security",
        "content-security-policy",
        "x-content-type-options",
        "x-frame-options",
        "referrer-policy",
        "permissions-policy",
        "server",
        "x-powered-by",
    ] {
        let values = response
            .headers()
            .get_all(key)
            .iter()
            .map(|v| v.to_str().map(str::to_owned))
            .collect::<Result<Vec<_>, _>>()
            .map_err(|_| Error::Headers)?;
        if !values.is_empty() {
            headers.insert(key.to_owned(), values.join(", "));
        }
    }
    let header_findings = crate::http_findings::assess_headers(&headers, status);
    let location = response
        .headers()
        .get("location")
        .map(|v| v.to_str().map(str::to_owned))
        .transpose()
        .map_err(|_| Error::InvalidTarget)?;
    if matches!(status, 301 | 302 | 303 | 307 | 308) {
        return Ok(Response {
            body: Body::default(),
            header_findings: Vec::new(),
            status,
            location,
            bytes: 0,
            truncated: false,
        });
    }
    let mut bytes = 0;
    let mut body = Vec::new();
    while let Some(chunk) = response.chunk().await.map_err(|_| Error::Network)? {
        if chunk.len() > MAX_BODY - bytes {
            body.extend_from_slice(&chunk[..MAX_BODY - bytes]);
            return Ok(Response {
                body: Body(body),
                header_findings,
                status,
                location,
                bytes: MAX_BODY,
                truncated: true,
            });
        }
        bytes += chunk.len();
        body.extend_from_slice(&chunk);
    }
    Ok(Response {
        body: Body(body),
        header_findings,
        status,
        location,
        bytes,
        truncated: false,
    })
}

async fn lookup(url: &Url) -> Result<Vec<SocketAddr>, Error> {
    let host = url.host_str().ok_or(Error::InvalidTarget)?;
    Ok(
        tokio::net::lookup_host((host, url.port_or_known_default().unwrap_or(0)))
            .await
            .map_err(|_| Error::Dns)?
            .take(33)
            .collect(),
    )
}
/// Redirect loop with injectable resolution/fetch so rebinding defenses are testable.
/// Every hop re-resolves, re-validates ALL answers and pins the chosen address.
async fn follow<F, Fut, G, Gut>(
    value: &str,
    start: Instant,
    mut resolve: F,
    mut fetch: G,
) -> Result<Observation, Error>
where
    F: FnMut(Url) -> Fut,
    Fut: std::future::Future<Output = Result<Vec<SocketAddr>, Error>>,
    G: FnMut(Url, SocketAddr) -> Gut,
    Gut: std::future::Future<Output = Result<Response, Error>>,
{
    let mut url = target(value)?;
    let mut evidence_url = value.to_owned();
    let mut chain = Vec::new();
    for redirects in 0..=3 {
        let addresses = resolve(url.clone()).await?;
        let address = validate_addresses(&addresses)?;
        let response = fetch(url.clone(), address).await?;
        chain.push((evidence_url.clone(), response.status));
        if matches!(response.status, 301 | 302 | 303 | 307 | 308) {
            let next = url
                .join(response.location.as_deref().ok_or(Error::InvalidTarget)?)
                .map_err(|_| Error::InvalidTarget)?;
            url = target(next.as_str())?;
            evidence_url = next.to_string();
            continue;
        }
        return Ok(Observation {
            schema_version: 1,
            final_url: evidence_url,
            chain,
            status: response.status,
            elapsed_ms: start.elapsed().as_millis() as u64,
            redirects,
            body_bytes: response.bytes,
            truncated: response.truncated,
            body: response.body,
            header_findings: if url.scheme() == "https" {
                response.header_findings
            } else {
                Vec::new()
            },
        });
    }
    Err(Error::Redirects)
}
/// One check, at most four requests. Timeout includes DNS, redirects and body reads.
/// A valid public target is NOT proof of ownership: callers must authorize it separately.
pub async fn check(value: &str, deadline: Duration) -> Result<Observation, Error> {
    if deadline.is_zero() || deadline > Duration::from_secs(40) {
        return Err(Error::InvalidTarget);
    }
    let start = Instant::now();
    tokio::time::timeout(
        deadline,
        follow(
            value,
            start,
            |u| async move { lookup(&u).await },
            |u, a| async move { pinned(&u, a).await },
        ),
    )
    .await
    .map_err(|_| Error::Timeout)?
}

/// Experimental native header assessment over the same pinned, bounded transport.
/// Returns no header findings after a downgrade to HTTP, matching Python.
/// Transport failures remain errors, never fabricated successful findings.
pub async fn check_headers(
    value: &str,
    deadline: Duration,
) -> Result<Vec<crate::findings::Finding>, Error> {
    Ok(check(value, deadline).await?.header_findings)
}

#[cfg(test)]
mod tests {
    use super::*;
    use tokio::{
        io::{AsyncReadExt, AsyncWriteExt},
        net::TcpListener,
    };
    #[test]
    fn rejects_unsafe_urls() {
        for value in [
            "file:///etc/passwd",
            "http://127.0.0.1",
            "http://2130706433",
            "http://[::1]",
            "https://example.com:8443",
            "https://user:pass@example.com",
            "https://example.com/#fragment",
            "http://host.internal",
            "http://localhost",
            "http://bad_name.com",
        ] {
            assert!(target(value).is_err(), "{value}");
        }
        assert!(target("https://example.com/path").is_ok());
    }
    #[test]
    fn rejects_special_and_mixed_answers() {
        for ip in [
            "0.0.0.0",
            "10.1.2.3",
            "100.100.100.100",
            "127.0.0.1",
            "169.254.169.254",
            "172.16.0.1",
            "192.168.1.1",
            "192.0.2.1",
            "198.18.0.1",
            "198.51.100.1",
            "203.0.113.1",
            "224.0.0.1",
            "255.255.255.255",
        ] {
            assert!(!public_v4(ip.parse().unwrap()), "{ip}");
        }
        assert!(
            validate_addresses(&[
                "1.1.1.1:80".parse().unwrap(),
                "127.0.0.1:80".parse().unwrap()
            ])
            .is_err()
        );
        assert!(validate_addresses(&["[2606:4700:4700::1111]:80".parse().unwrap()]).is_err());
        assert!(validate_addresses(&["1.1.1.1:80".parse().unwrap()]).is_ok());
    }
    async fn fixture(reply: Vec<u8>) -> (SocketAddr, tokio::task::JoinHandle<()>) {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address = listener.local_addr().unwrap();
        let task = tokio::spawn(async move {
            let (mut socket, _) = listener.accept().await.unwrap();
            let mut request = vec![0; 4096];
            let n = socket.read(&mut request).await.unwrap();
            assert!(
                String::from_utf8_lossy(&request[..n])
                    .to_lowercase()
                    .contains("host: fixture.example")
            );
            let _ = socket.write_all(&reply).await;
        });
        (address, task)
    }
    #[tokio::test]
    async fn pins_ip_and_caps_response() {
        let mut data =
            b"HTTP/1.1 200 OK\r\nContent-Length: 70000\r\nConnection: close\r\n\r\n".to_vec();
        data.extend(vec![b'x'; 70000]);
        let (address, task) = fixture(data).await;
        let url = Url::parse(&format!("http://fixture.example:{}/", address.port())).unwrap();
        let result = pinned(&url, address).await.unwrap();
        assert_eq!(result.status, 200);
        assert_eq!(result.bytes, MAX_BODY);
        assert!(result.truncated);
        assert_eq!(result.body.bytes().len(), MAX_BODY);
        assert!(result.body.bytes().iter().all(|b| *b == b'x'));
        assert!(!format!("{:?}", result.body).contains("xxx"));
        task.await.unwrap();
    }
    #[tokio::test]
    async fn network_headers_produce_findings_without_cookie_leaks() {
        let (address, task) = fixture(
            b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nStrict-Transport-Security: max-age=100\r\nSet-Cookie: session=fixture-secret\r\nX-Private: fixture-private\r\nContent-Length: 0\r\n\r\n".to_vec()
        ).await;
        let url = Url::parse(&format!("http://fixture.example:{}/", address.port())).unwrap();
        let response = pinned(&url, address).await.unwrap();
        assert_eq!(response.header_findings.len(), 7);
        let hsts = response
            .header_findings
            .iter()
            .find(|f| f.id == "http.strict-transport-security")
            .unwrap();
        assert_eq!(hsts.status, crate::findings::Status::Ok);
        let json = serde_json::to_string(&response.header_findings).unwrap();
        assert!(!json.contains("fixture-secret"));
        assert!(!json.contains("fixture-private"));
        task.await.unwrap();
    }

    #[tokio::test]
    async fn downgrade_suppresses_headers_and_observation_stays_minimal() {
        for scheme in ["https", "http"] {
            let findings =
                crate::http_findings::assess_headers(&std::collections::BTreeMap::new(), 200);
            let result = follow(
                &format!("{scheme}://fixture.example/"),
                Instant::now(),
                |_: Url| async { Ok(vec!["1.1.1.1:443".parse().unwrap()]) },
                move |_: Url, _: SocketAddr| {
                    let header_findings = findings.clone();
                    async move {
                        Ok(Response {
                            body: Body::default(),
                            header_findings,
                            status: 200,
                            location: None,
                            bytes: 0,
                            truncated: false,
                        })
                    }
                },
            )
            .await
            .unwrap();
            assert_eq!(
                result.header_findings.len(),
                if scheme == "https" { 7 } else { 0 }
            );
            let json = serde_json::to_value(&result).unwrap();
            assert_eq!(json.as_object().unwrap().len(), 6);
            assert!(json.get("header_findings").is_none());
        }
    }

    #[tokio::test]
    async fn never_follows_redirect_automatically() {
        let (address, task) = fixture(
            b"HTTP/1.1 302 Found\r\nLocation: http://169.254.169.254/\r\nContent-Length: 0\r\n\r\n"
                .to_vec(),
        )
        .await;
        let url = Url::parse(&format!("http://fixture.example:{}/", address.port())).unwrap();
        let result = pinned(&url, address).await.unwrap();
        assert_eq!(result.status, 302);
        assert!(target(result.location.as_deref().unwrap()).is_err());
        task.await.unwrap();
    }
    #[tokio::test]
    async fn stalled_headers_can_be_cancelled() {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address = listener.local_addr().unwrap();
        let server = tokio::spawn(async move {
            let (mut socket, _) = listener.accept().await.unwrap();
            let mut request = [0; 4096];
            let _ = socket.read(&mut request).await;
            tokio::time::sleep(Duration::from_secs(2)).await;
        });
        let url = Url::parse(&format!("http://fixture.example:{}/", address.port())).unwrap();
        assert!(
            tokio::time::timeout(Duration::from_millis(50), pinned(&url, address))
                .await
                .is_err()
        );
        server.abort();
        let _ = server.await;
    }
    #[tokio::test]
    async fn public_api_rejects_local_targets_before_connecting() {
        assert_eq!(
            check("http://127.0.0.1/", Duration::from_secs(1))
                .await
                .unwrap_err(),
            Error::InvalidTarget
        );
        assert_eq!(
            check("https://example.com/", Duration::ZERO)
                .await
                .unwrap_err(),
            Error::InvalidTarget
        );
    }

    #[allow(deprecated)] // local test fixture only; post-quantum ciphers irrelevant here
    async fn tls_fixture(
        name: &str,
    ) -> (
        SocketAddr,
        reqwest::Certificate,
        tokio::task::JoinHandle<Option<String>>,
    ) {
        use rustls::pki_types::PrivatePkcs8KeyDer;
        use tokio_rustls::{TlsAcceptor, rustls};
        let key = rcgen::KeyPair::generate().unwrap();
        let mut params = rcgen::CertificateParams::new(vec![name.to_owned()]).unwrap();
        if name == "expired.example" {
            params.not_before = rcgen::date_time_ymd(2020, 1, 1);
            params.not_after = rcgen::date_time_ymd(2021, 1, 1);
        }
        let certified = rcgen::CertifiedKey {
            cert: params.self_signed(&key).unwrap(),
            key_pair: key,
        };
        let certificate = reqwest::Certificate::from_der(certified.cert.der()).unwrap();
        let config = rustls::ServerConfig::builder_with_provider(std::sync::Arc::new(
            rustls::crypto::ring::default_provider(),
        ))
        .with_safe_default_protocol_versions()
        .unwrap()
        .with_no_client_auth()
        .with_single_cert(
            vec![certified.cert.der().clone()],
            PrivatePkcs8KeyDer::from(certified.key_pair.serialize_der()).into(),
        )
        .unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address = listener.local_addr().unwrap();
        let task = tokio::spawn(async move {
            let (socket, _) = listener.accept().await.unwrap();
            let Ok(mut stream) = TlsAcceptor::from(std::sync::Arc::new(config))
                .accept(socket)
                .await
            else {
                return None;
            };
            let sni = stream.get_ref().1.server_name().map(str::to_owned);
            let mut input = [0; 4096];
            let _ = stream.read(&mut input).await;
            let _ = stream
                .write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok")
                .await;
            let _ = stream.shutdown().await;
            sni
        });
        (address, certificate, task)
    }
    #[tokio::test]
    async fn tls_pinning_preserves_sni_and_verifies_hostname() {
        let (address, root, server) = tls_fixture("fixture.example").await;
        let url = Url::parse(&format!("https://fixture.example:{}/", address.port())).unwrap();
        // Test root is scoped to this private client, never installed in production.
        let client = client_builder("fixture.example", address)
            .add_root_certificate(root)
            .build()
            .unwrap();
        let response = request(&url, address, client).await.unwrap();
        assert_eq!(response.status, 200);
        assert_eq!(response.header_findings.len(), 7);
        assert_eq!(server.await.unwrap().as_deref(), Some("fixture.example"));
    }
    #[tokio::test]
    async fn tls_rejects_untrusted_certificate() {
        let (address, _, server) = tls_fixture("fixture.example").await;
        let url = Url::parse(&format!("https://fixture.example:{}/", address.port())).unwrap();
        assert!(pinned(&url, address).await.is_err());
        server.await.unwrap();
    }
    #[tokio::test]
    async fn tls_rejects_trusted_certificate_for_wrong_hostname() {
        let (address, root, server) = tls_fixture("other.example").await;
        let url = Url::parse(&format!("https://fixture.example:{}/", address.port())).unwrap();
        let client = client_builder("fixture.example", address)
            .add_root_certificate(root)
            .build()
            .unwrap();
        assert!(request(&url, address, client).await.is_err());
        server.await.unwrap();
    }

    #[test]
    fn dual_stack_validates_all_answers_but_selects_ipv4() {
        let public = "[2606:4700:4700::1111]:443".parse().unwrap();
        let v4 = "1.1.1.1:443".parse().unwrap();
        assert_eq!(validate_addresses(&[public, v4]).unwrap(), v4);
        for ip in [
            "::1",
            "::ffff:127.0.0.1",
            "64:ff9b::a00:1",
            "fc00::1",
            "fe80::1",
            "2002:7f00:1::",
            "2001:db8::1",
            "2001::1",
            "3fff::1",
            "ff02::1",
        ] {
            let private = SocketAddr::new(ip.parse().unwrap(), 443);
            assert!(validate_addresses(&[v4, private]).is_err(), "{ip}");
        }
    }

    #[tokio::test]
    #[ignore = "controlled HTTP benchmark; run separately in release mode"]
    async fn benchmark_real_http() {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address = listener.local_addr().unwrap();
        let server = tokio::spawn(async move {
            let mut connections = tokio::task::JoinSet::new();
            loop {
                tokio::select! {
                    accepted = listener.accept() => {
                        let (mut socket, _) = accepted.unwrap();
                        connections.spawn(async move {
                            let mut input = [0;4096];
                            let _ = socket.read(&mut input).await;
                            tokio::time::sleep(Duration::from_millis(10)).await;
                            let _ = socket.write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok").await;
                        });
                    }
                    _ = connections.join_next(), if !connections.is_empty() => {}
                }
            }
        });
        for concurrency in [1, 4, 16] {
            let started = Instant::now();
            let results = crate::run_batch(
                (0..128).collect(),
                concurrency,
                Duration::from_secs(10),
                |_| async move {
                    let url =
                        Url::parse(&format!("http://fixture.example:{}/", address.port())).unwrap();
                    let start = Instant::now();
                    let result = pinned(&url, address).await.map_err(|_| ())?;
                    if result.status != 200 || result.bytes != 2 {
                        return Err(());
                    }
                    Ok(start.elapsed().as_secs_f64() * 1000.0)
                },
            )
            .await
            .unwrap();
            let mut times: Vec<f64> = results
                .into_iter()
                .map(|(_, result)| match result {
                    crate::Outcome::Completed(value) => value,
                    _ => panic!("benchmark request failed"),
                })
                .collect();
            times.sort_by(f64::total_cmp);
            println!(
                "{}",
                serde_json::json!({"benchmark":"loopback_http_10ms","runtime":"rust_reqwest",
                "jobs":128,"concurrency":concurrency,"elapsed_ms":started.elapsed().as_secs_f64()*1000.0,
                "p50_ms":times[63],"p95_ms":times[121],"p99_ms":times[126]})
            );
        }
        server.abort();
        let _ = server.await;
    }

    #[tokio::test]
    async fn tls_rejects_expired_certificate_even_with_test_root() {
        let (address, root, server) = tls_fixture("expired.example").await;
        let url = Url::parse(&format!("https://expired.example:{}/", address.port())).unwrap();
        let client = client_builder("expired.example", address)
            .add_root_certificate(root)
            .build()
            .unwrap();
        assert!(request(&url, address, client).await.is_err());
        server.await.unwrap();
    }
    #[tokio::test]
    async fn oversized_headers_are_rejected() {
        let data = format!(
            "HTTP/1.1 200 OK\r\nX-Large: {}\r\nContent-Length: 0\r\n\r\n",
            "x".repeat(40000)
        );
        let (address, server) = fixture(data.into_bytes()).await;
        let url = Url::parse(&format!("http://fixture.example:{}/", address.port())).unwrap();
        assert!(pinned(&url, address).await.is_err());
        server.await.unwrap();
    }

    fn redirect(location: &str) -> Response {
        Response {
            body: Body::default(),
            header_findings: Vec::new(),
            status: 302,
            location: Some(location.to_owned()),
            bytes: 0,
            truncated: false,
        }
    }
    #[tokio::test]
    async fn dns_rebinding_on_redirect_is_blocked_before_connecting() {
        use std::sync::{Arc, Mutex};
        let connections = Arc::new(Mutex::new(Vec::new()));
        let log = connections.clone();
        let result = follow(
            "https://first.example/",
            Instant::now(),
            |url: Url| {
                let host = url.host_str().unwrap().to_owned();
                async move {
                    Ok(vec![if host == "first.example" {
                        "93.184.216.34:443".parse().unwrap()
                    } else {
                        "127.0.0.1:443".parse().unwrap()
                    }])
                }
            },
            move |url: Url, address: SocketAddr| {
                log.lock()
                    .unwrap()
                    .push((url.host_str().unwrap().to_owned(), address));
                async move { Ok(redirect("https://second.example/")) }
            },
        )
        .await;
        assert_eq!(result.unwrap_err(), Error::BlockedAddress);
        assert_eq!(
            connections.lock().unwrap().len(),
            1,
            "must not connect to rebound address"
        );
    }
    #[tokio::test]
    async fn each_redirect_re_resolves_and_pins_the_new_answer() {
        use std::sync::{Arc, Mutex};
        let seen = Arc::new(Mutex::new(Vec::new()));
        let log = seen.clone();
        let a: SocketAddr = "93.184.216.34:443".parse().unwrap();
        let b: SocketAddr = "93.184.216.35:443".parse().unwrap();
        let result = follow(
            "https://first.example/",
            Instant::now(),
            |url: Url| {
                let first = url.host_str() == Some("first.example");
                async move { Ok(vec![if first { a } else { b }]) }
            },
            move |url: Url, address: SocketAddr| {
                let first = url.host_str() == Some("first.example");
                log.lock().unwrap().push(address);
                async move {
                    Ok(if first {
                        redirect("https://second.example/")
                    } else {
                        Response {
                            body: Body::default(),
                            header_findings: Vec::new(),
                            status: 200,
                            location: None,
                            bytes: 2,
                            truncated: false,
                        }
                    })
                }
            },
        )
        .await
        .unwrap();
        assert_eq!(result.redirects, 1);
        assert_eq!(
            *seen.lock().unwrap(),
            vec![a, b],
            "second hop must pin the fresh answer"
        );
    }
    #[tokio::test]
    async fn redirect_loop_and_missing_location_are_rejected() {
        let result = follow(
            "https://loop.example/",
            Instant::now(),
            |_: Url| async { Ok(vec!["93.184.216.34:443".parse().unwrap()]) },
            |_: Url, _: SocketAddr| async { Ok(redirect("https://loop.example/")) },
        )
        .await;
        assert_eq!(result.unwrap_err(), Error::Redirects);
        let result = follow(
            "https://loop.example/",
            Instant::now(),
            |_: Url| async { Ok(vec!["93.184.216.34:443".parse().unwrap()]) },
            |_: Url, _: SocketAddr| async {
                Ok(Response {
                    body: Body::default(),
                    header_findings: Vec::new(),
                    status: 302,
                    location: None,
                    bytes: 0,
                    truncated: false,
                })
            },
        )
        .await;
        assert_eq!(result.unwrap_err(), Error::InvalidTarget);
    }
    #[tokio::test]
    async fn connection_to_unpinned_address_is_rejected() {
        // Same port on two loopback IPs: reqwest's resolve override keeps the URL
        // port, so distinct IPs are required to observe a real pinning mismatch.
        let reply = b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n".to_vec();
        let listener_a = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address_a = listener_a.local_addr().unwrap();
        let listener_b = TcpListener::bind(("127.0.0.2", address_a.port()))
            .await
            .unwrap();
        let address_b = listener_b.local_addr().unwrap();
        let serve = |listener: TcpListener, reply: Vec<u8>| {
            tokio::spawn(async move {
                let (mut socket, _) = listener.accept().await.unwrap();
                let mut input = [0; 4096];
                let _ = socket.read(&mut input).await;
                let _ = socket.write_all(&reply).await;
            })
        };
        let server_a = serve(listener_a, reply.clone());
        let server_b = serve(listener_b, reply);
        let url = Url::parse(&format!("http://fixture.example:{}/", address_a.port())).unwrap();
        // Client actually connects to B while the caller pinned A: must be rejected.
        let client = client_builder("fixture.example", address_b)
            .build()
            .unwrap();
        assert_eq!(
            request(&url, address_a, client).await.unwrap_err(),
            Error::BlockedAddress
        );
        server_a.abort();
        let _ = server_a.await;
        server_b.await.unwrap();
    }
    #[tokio::test]
    async fn malformed_responses_fail_without_panicking() {
        for reply in [
            b"NOT-HTTP garbage\r\n\r\n".to_vec(),
            b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nZZZZ\r\n".to_vec(),
        ] {
            let (address, server) = fixture(reply).await;
            let url = Url::parse(&format!("http://fixture.example:{}/", address.port())).unwrap();
            assert!(pinned(&url, address).await.is_err());
            server.await.unwrap();
        }
    }
    #[tokio::test]
    async fn chunked_body_without_content_length_is_capped() {
        let mut data = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n".to_vec();
        for _ in 0..16 {
            data.extend(b"4000\r\n");
            data.extend(vec![b'x'; 0x4000]);
            data.extend(b"\r\n");
        }
        data.extend(b"0\r\n\r\n");
        let (address, server) = fixture(data).await;
        let url = Url::parse(&format!("http://fixture.example:{}/", address.port())).unwrap();
        let result = pinned(&url, address).await.unwrap();
        assert_eq!(result.bytes, MAX_BODY);
        assert!(result.truncated);
        server.await.unwrap();
    }
}
