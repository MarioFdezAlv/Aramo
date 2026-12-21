//! Private scan RPC compatible with the existing worker. No database, no public bind.
use crate::{
    dns_category, dns_transport::Resolver, email_category, findings::Finding, http_category,
    tls_category,
};
use serde::Deserialize;
use std::{io, net::SocketAddr, sync::Arc, time::Duration};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::{TcpListener, TcpStream},
    sync::Semaphore,
    task::JoinSet,
    time::{Instant, timeout, timeout_at},
};

const MAX_HEADER_BYTES: usize = 8192;
const MAX_BODY_BYTES: usize = 2048;
const MAX_RESPONSE_BYTES: usize = 512 * 1024;
const REQUEST_TIMEOUT: Duration = Duration::from_secs(5);
const SCAN_TIMEOUT: Duration = Duration::from_secs(40);
const MAX_CONCURRENCY: usize = 4;
const CATEGORIES: [&str; 7] = ["dns", "email", "tls", "http", "spf", "dmarc", "dkim"];

#[derive(Debug, Deserialize)]
struct WireRequest {
    domain: String,
    category: String,
    #[serde(default)]
    selector: String,
}

#[derive(Debug, PartialEq, Eq)]
pub struct InvalidInput;

/// Python-compatible validation for a hostname supplied to the private RPC.
pub fn domain_name(value: &str) -> Result<String, InvalidInput> {
    if value.chars().count() > 253 {
        return Err(InvalidInput);
    }
    let trimmed = value.trim().trim_end_matches('.').to_lowercase();
    let ascii = idna::domain_to_ascii(&trimmed).map_err(|_| InvalidInput)?;
    if ascii.len() > 253 {
        return Err(InvalidInput);
    }
    let labels: Vec<_> = ascii.split('.').collect();
    let suffix = *labels.last().ok_or(InvalidInput)?;
    let valid_suffix =
        (suffix.len() >= 2 && suffix.len() <= 63 && suffix.bytes().all(|c| c.is_ascii_lowercase()))
            || (suffix.starts_with("xn--")
                && suffix.len() > 4
                && suffix
                    .bytes()
                    .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'-'));
    if labels.len() < 2
        || !valid_suffix
        || labels.iter().any(|label| {
            label.is_empty()
                || label.len() > 63
                || !label
                    .bytes()
                    .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'-')
                || label.starts_with('-')
                || label.ends_with('-')
        })
        || ["local", "localhost", "internal", "test", "invalid", "onion"].contains(&suffix)
    {
        return Err(InvalidInput);
    }
    Ok(ascii)
}

pub fn selector_name(value: &str) -> Result<String, InvalidInput> {
    if value.is_empty() {
        return Ok(String::new());
    }
    if value.len() > 100
        || value.split('.').any(|label| {
            label.is_empty()
                || label.len() > 63
                || !label
                    .bytes()
                    .all(|c| c.is_ascii_alphanumeric() || c == b'_' || c == b'-')
        })
    {
        return Err(InvalidInput);
    }
    Ok(value.to_owned())
}

fn token_matches(header: &str, token: &str) -> bool {
    let expected = format!("Bearer {token}");
    let left = header.as_bytes();
    let right = expected.as_bytes();
    let mut diff = left.len() ^ right.len();
    for index in 0..left.len().max(right.len()) {
        diff |= usize::from(
            left.get(index).copied().unwrap_or(0) ^ right.get(index).copied().unwrap_or(0),
        );
    }
    diff == 0
}

async fn write_response(
    stream: &mut TcpStream,
    status: u16,
    content_type: &str,
    body: &[u8],
) -> io::Result<()> {
    let reason = match status {
        200 => "OK",
        400 => "Bad Request",
        403 => "Forbidden",
        503 => "Service Unavailable",
        _ => "Error",
    };
    let headers = format!(
        "HTTP/1.1 {status} {reason}\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n",
        body.len()
    );
    timeout(REQUEST_TIMEOUT, async {
        stream.write_all(headers.as_bytes()).await?;
        stream.write_all(body).await?;
        stream.shutdown().await
    })
    .await
    .map_err(|_| io::Error::new(io::ErrorKind::TimedOut, "response timeout"))?
}

async fn read_request(stream: &mut TcpStream, token: &str) -> Result<WireRequest, u16> {
    let deadline = Instant::now() + REQUEST_TIMEOUT;
    let mut buffer = Vec::with_capacity(1024);
    let end = loop {
        if let Some(position) = buffer.windows(4).position(|window| window == b"\r\n\r\n") {
            if position + 4 > MAX_HEADER_BYTES {
                return Err(400);
            }
            break position;
        }
        if buffer.len() >= MAX_HEADER_BYTES {
            return Err(400);
        }
        let mut chunk = [0_u8; 1024];
        // Do not let the final read carry the header beyond its advertised bound.
        let read_limit = chunk.len().min(MAX_HEADER_BYTES - buffer.len());
        let read = timeout_at(deadline, stream.read(&mut chunk[..read_limit]))
            .await
            .map_err(|_| 400_u16)?
            .map_err(|_| 400_u16)?;
        if read == 0 {
            return Err(400);
        }
        buffer.extend_from_slice(&chunk[..read]);
    };
    let header_text = String::from_utf8_lossy(&buffer[..end]);
    let mut lines = header_text.split("\r\n");
    let mut request_line = lines.next().unwrap_or("").split_whitespace();
    let method = request_line.next().unwrap_or("");
    let path = request_line.next().unwrap_or("");
    let version = request_line.next().unwrap_or("");
    if !matches!(version, "HTTP/1.0" | "HTTP/1.1") || request_line.next().is_some() {
        return Err(400);
    }
    if method != "POST" || path != "/scan" {
        return Err(403);
    }
    let mut authorization: Option<&str> = None;
    let mut content_length: Option<usize> = None;
    for line in lines {
        let Some((name, value)) = line.split_once(':') else {
            return Err(400);
        };
        let name = name.trim();
        let value = value.trim();
        if name.eq_ignore_ascii_case("authorization") {
            if authorization.replace(value).is_some() {
                return Err(400);
            }
        } else if name.eq_ignore_ascii_case("content-length") {
            if content_length.is_some() {
                return Err(400);
            }
            content_length = Some(value.parse().map_err(|_| 400_u16)?);
        }
    }
    if !authorization.is_some_and(|value| token_matches(value, token)) {
        return Err(403);
    }
    let length = content_length.ok_or(400_u16)?;
    if !(1..=MAX_BODY_BYTES).contains(&length) {
        return Err(400);
    }
    let mut body = buffer[end + 4..].to_vec();
    if body.len() > length {
        return Err(400);
    }
    while body.len() < length {
        let mut chunk = [0_u8; 1024];
        let read = timeout_at(deadline, stream.read(&mut chunk))
            .await
            .map_err(|_| 400_u16)?
            .map_err(|_| 400_u16)?;
        if read == 0 {
            return Err(400);
        }
        body.extend_from_slice(&chunk[..read]);
        if body.len() > length {
            return Err(400);
        }
    }
    let request: WireRequest = serde_json::from_slice(&body).map_err(|_| 400_u16)?;
    if !CATEGORIES.contains(&request.category.as_str()) {
        return Err(400);
    }
    Ok(WireRequest {
        domain: domain_name(&request.domain).map_err(|_| 400_u16)?,
        category: request.category,
        selector: selector_name(&request.selector).map_err(|_| 400_u16)?,
    })
}

fn unavailable(category: &str) -> Finding {
    Finding {
        id: format!("{category}.unavailable"),
        name: "Comprobación incompleta".into(),
        category: category.into(),
        status: crate::findings::Status::Unknown,
        severity: "informativa".into(),
        evidence: "Límite o fallo de la comprobación.".into(),
        explanation: "No se dispone de evidencia suficiente.".into(),
        consequences: "No puede evaluarse esta categoría.".into(),
        recommendation: "Vuelve a intentarlo y revisa los registros operativos si persiste.".into(),
        docs: vec![],
        weight: 1,
    }
}

async fn dispatch(domain: String, selector: String, category: String) -> Vec<Finding> {
    match category.as_str() {
        "dns" => dns_category::scan(&domain).await,
        "email" => email_category::scan(&domain, &selector, None).await,
        "spf" | "dmarc" | "dkim" => email_category::scan(&domain, &selector, Some(&category)).await,
        "tls" => match Resolver::new() {
            Ok(mut resolver) => tls_category::scan(&domain, &mut resolver).await,
            Err(_) => vec![unavailable(&category)],
        },
        "http" => http_category::scan(&domain).await,
        _ => vec![unavailable(&category)],
    }
}

async fn handle_connection(mut stream: TcpStream, token: Arc<String>) -> io::Result<()> {
    let request = match read_request(&mut stream, &token).await {
        Ok(request) => request,
        Err(status) => {
            let message = match status {
                403 => "forbidden",
                503 => "busy",
                _ => "bad request",
            };
            return write_response(
                &mut stream,
                status,
                "text/plain; charset=utf-8",
                message.as_bytes(),
            )
            .await;
        }
    };
    let WireRequest {
        domain,
        selector,
        category,
    } = request;
    let mut task = tokio::spawn(async move { dispatch(domain, selector, category).await });
    let outcome = timeout(SCAN_TIMEOUT, &mut task).await;
    let findings = match outcome {
        Ok(Ok(findings)) => findings,
        Ok(Err(_)) => {
            return write_response(
                &mut stream,
                503,
                "text/plain; charset=utf-8",
                b"scan failed",
            )
            .await;
        }
        Err(_) => {
            task.abort();
            let _ = task.await;
            return write_response(
                &mut stream,
                503,
                "text/plain; charset=utf-8",
                b"scan timeout",
            )
            .await;
        }
    };
    let body = match serde_json::to_vec(&findings) {
        Ok(body) if body.len() <= MAX_RESPONSE_BYTES => body,
        _ => {
            return write_response(
                &mut stream,
                503,
                "text/plain; charset=utf-8",
                b"scan response too large",
            )
            .await;
        }
    };
    write_response(&mut stream, 200, "application/json", &body).await
}

pub async fn serve(listener: TcpListener, token: String) -> io::Result<()> {
    serve_with_permits(listener, token, Arc::new(Semaphore::new(MAX_CONCURRENCY))).await
}

async fn serve_with_permits(
    listener: TcpListener,
    token: String,
    permits: Arc<Semaphore>,
) -> io::Result<()> {
    let token = Arc::new(token);
    let mut tasks = JoinSet::new();
    loop {
        while tasks.try_join_next().is_some() {}
        let (stream, _) = tokio::select! {
            result = listener.accept() => result?,
            Some(_) = tasks.join_next(), if !tasks.is_empty() => continue,
        };
        let Ok(permit) = permits.clone().try_acquire_owned() else {
            // Best-effort overload response: never allocate a task or await a slow
            // peer here. A partial write closes the connection; callers must treat
            // either 503 or disconnect as overload/failure, not a successful scan.
            let mut response = &b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 4\r\nConnection: close\r\n\r\nbusy"[..];
            while !response.is_empty() {
                match stream.try_write(response) {
                    Ok(0) | Err(_) => break,
                    Ok(written) => response = &response[written..],
                }
            }
            continue;
        };
        let token = token.clone();
        tasks.spawn(async move {
            let _permit = permit;
            let _ = handle_connection(stream, token).await;
        });
    }
}

async fn healthcheck_at(address: SocketAddr) -> bool {
    timeout(Duration::from_secs(2), async {
        let mut stream = TcpStream::connect(address).await.ok()?;
        // An unauthenticated wrong-method request proves HTTP progress and releases
        // its concurrency permit immediately; a bare TCP connect would hold one
        // until the request timeout without exercising the service.
        stream
            .write_all(b"GET /scan HTTP/1.0\r\nHost: localhost\r\n\r\n")
            .await
            .ok()?;
        let mut response = [0_u8; 64];
        let read = stream.read(&mut response).await.ok()?;
        Some(response[..read].starts_with(b"HTTP/1.1 403"))
    })
    .await
    .ok()
    .flatten()
    .unwrap_or(false)
}

pub async fn healthcheck() -> bool {
    healthcheck_at(SocketAddr::from(([127, 0, 0, 1], 9000))).await
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::findings::Status;

    #[test]
    fn domain_validation_matches_python_network_rules() {
        assert_eq!(domain_name("  MAÑANA.es. ").unwrap(), "xn--maana-pta.es");
        for value in [
            "localhost",
            "127.0.0.1",
            "2130706433",
            "0x7f000001",
            "http://example.com",
            "example.com:80",
            "example.com/path",
            "example.com@localhost",
            "x.internal",
            "x.local",
            "example.com\nHost: localhost",
            "[::1]",
            "foo..com",
            "-foo.com",
            &format!("{}.com", "a".repeat(64)),
        ] {
            assert!(domain_name(value).is_err(), "{value:?}");
        }
        assert_eq!(selector_name("selector1.eu").unwrap(), "selector1.eu");
        assert!(selector_name("foo/../../secret").is_err());
        assert_eq!(selector_name("").unwrap(), "");
    }

    #[test]
    fn constant_time_token_comparison_rejects_mismatch() {
        assert!(token_matches("Bearer abc", "abc"));
        assert!(!token_matches("Bearer abd", "abc"));
        assert!(!token_matches("Bearer abc ", "abc"));
        assert!(!token_matches("abc", "abc"));
    }

    #[test]
    fn unavailable_shape_matches_python_fallback() {
        let finding = unavailable("tls");
        assert_eq!(finding.id, "tls.unavailable");
        assert_eq!(finding.status, Status::Unknown);
        assert_eq!(finding.weight, 1);
        assert!(finding.docs.is_empty());
    }

    async fn start_test_server() -> (SocketAddr, tokio::task::JoinHandle<()>) {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address = listener.local_addr().unwrap();
        let task = tokio::spawn(async move {
            let _ = serve(listener, "fixture-token".into()).await;
        });
        (address, task)
    }

    async fn exchange(address: SocketAddr, request: &str) -> String {
        let mut stream = TcpStream::connect(address).await.unwrap();
        stream.write_all(request.as_bytes()).await.unwrap();
        let mut response = String::new();
        stream.read_to_string(&mut response).await.unwrap();
        response
    }

    #[tokio::test]
    async fn rpc_rejects_unauthorized_malformed_and_unknown_category_without_scanning() {
        let (address, task) = start_test_server().await;
        let unauthorized = exchange(address, "POST /scan HTTP/1.1\r\nHost: localhost\r\nAuthorization: Bearer wrong\r\nContent-Length: 2\r\n\r\n{}").await;
        assert!(unauthorized.starts_with("HTTP/1.1 403"));
        let body = r#"{}"#;
        let malformed = exchange(address, &format!("POST /scan HTTP/1.1\r\nHost: localhost\r\nAuthorization: Bearer fixture-token\r\nContent-Length: {}\r\n\r\n{}", body.len(), body)).await;
        assert!(malformed.starts_with("HTTP/1.1 400"));
        let body = r#"{"domain":"example.com","category":"unknown"}"#;
        let unknown = exchange(address, &format!("POST /scan HTTP/1.1\r\nHost: localhost\r\nAuthorization: Bearer fixture-token\r\nContent-Length: {}\r\n\r\n{}", body.len(), body)).await;
        assert!(unknown.starts_with("HTTP/1.1 400"));
        let oversized = format!(
            "POST /scan HTTP/1.1\r\nHost: localhost\r\nAuthorization: Bearer fixture-token\r\nX-Fill: {}\r\nContent-Length: 2\r\n\r\n{{}}",
            "a".repeat(MAX_HEADER_BYTES)
        );
        assert!(
            exchange(address, &oversized)
                .await
                .starts_with("HTTP/1.1 400")
        );
        let invalid_version = "POST /scan HTTP/1.invalid\r\nAuthorization: Bearer fixture-token\r\nContent-Length: 2\r\n\r\n{}";
        assert!(
            exchange(address, invalid_version)
                .await
                .starts_with("HTTP/1.1 400")
        );
        task.abort();
    }

    #[tokio::test]
    async fn overload_closes_connections_and_recovers_without_waiting_for_peers() {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address = listener.local_addr().unwrap();
        let permits = Arc::new(Semaphore::new(0));
        let server_permits = permits.clone();
        let task = tokio::spawn(serve_with_permits(
            listener,
            "fixture-token".into(),
            server_permits,
        ));
        timeout(Duration::from_secs(2), async {
            for _ in 0..64 {
                let mut stream = TcpStream::connect(address).await.unwrap();
                let mut response = Vec::new();
                stream.read_to_end(&mut response).await.unwrap();
                let expected = b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 4\r\nConnection: close\r\n\r\nbusy";
                assert_eq!(response, expected);
            }
        }).await.unwrap();
        permits.add_permits(MAX_CONCURRENCY);
        assert!(healthcheck_at(address).await);
        task.abort();
    }

    #[tokio::test]
    async fn healthcheck_proves_http_progress_without_holding_permits() {
        let (address, task) = start_test_server().await;
        for _ in 0..(MAX_CONCURRENCY * 2) {
            assert!(healthcheck_at(address).await);
        }
        let unauthorized = exchange(
            address,
            "POST /scan HTTP/1.1\r\nAuthorization: Bearer wrong\r\nContent-Length: 2\r\n\r\n{}",
        )
        .await;
        assert!(unauthorized.starts_with("HTTP/1.1 403"));
        task.abort();
        let _ = task.await;
        assert!(!healthcheck_at(address).await);
    }
}
