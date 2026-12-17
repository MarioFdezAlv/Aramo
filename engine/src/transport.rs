//! Public-only experimental transport. No runtime switch permits private targets.
use std::{net::{IpAddr, Ipv4Addr, SocketAddr}, time::{Duration, Instant}};
use reqwest::{redirect::Policy, Client};
use serde::Serialize;
use url::{Host, Url};

const MAX_BODY: usize = 65536;
const MAX_HEADERS: usize = 32768;

#[derive(Debug, PartialEq, Eq)]
pub enum Error { InvalidTarget, BlockedAddress, Dns, Timeout, Network, Headers, Redirects }
#[derive(Debug, Serialize)]
pub struct Observation {
    pub schema_version: u8,
    pub status: u16,
    pub elapsed_ms: u64,
    pub redirects: usize,
    pub body_bytes: usize,
    pub truncated: bool,
    // Raw content, URLs, cookie values and headers are deliberately not serialized.
}

fn target(value: &str) -> Result<Url, Error> {
    if value.len() > 2048 { return Err(Error::InvalidTarget); }
    let url = Url::parse(value).map_err(|_| Error::InvalidTarget)?;
    if !matches!(url.scheme(), "http" | "https") || !url.username().is_empty()
        || url.password().is_some() || url.fragment().is_some()
        || url.port_or_known_default() != Some(if url.scheme() == "https" {443} else {80}) {
        return Err(Error::InvalidTarget);
    }
    match url.host() {
        Some(Host::Domain(host)) if host.contains('.') && !host.ends_with('.') => {
            let suffix = host.rsplit('.').next().unwrap_or("");
            if ["local", "localhost", "internal", "test", "invalid", "onion"].contains(&suffix)
                || host.len() > 253 || host.split('.').any(|label| label.is_empty() || label.len() > 63
                || label.starts_with('-') || label.ends_with('-')
                || !label.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'-')) {
                return Err(Error::InvalidTarget);
            }
        }
        _ => return Err(Error::InvalidTarget),
    }
    Ok(url)
}

fn public_v4(ip: Ipv4Addr) -> bool {
    let [a,b,c,_] = ip.octets();
    // Conservative special-use deny set. IPv6 is unsupported, not silently trusted.
    !(a == 0 || a == 10 || a == 127 || a >= 224
      || (a == 100 && (64..=127).contains(&b))
      || (a == 169 && b == 254) || (a == 172 && (16..=31).contains(&b))
      || (a == 192 && (b == 0 || b == 168 || (b == 88 && c == 99)))
      || (a == 198 && (b == 18 || b == 19 || (b == 51 && c == 100)))
      || (a == 203 && b == 0 && c == 113))
}
fn validate_addresses(addresses: &[SocketAddr]) -> Result<SocketAddr, Error> {
    if addresses.is_empty() || addresses.len() > 32 { return Err(Error::Dns); }
    if addresses.iter().any(|a| !matches!(a.ip(), IpAddr::V4(ip) if public_v4(ip))) {
        return Err(Error::BlockedAddress);
    }
    Ok(addresses[0])
}

struct Response { status: u16, location: Option<String>, bytes: usize, truncated: bool }
// Private transport primitive. Only check() is public; tests can inject loopback here
// without an environment variable or feature that weakens production validation.
async fn pinned(url: &Url, address: SocketAddr) -> Result<Response, Error> {
    let host = url.host_str().ok_or(Error::InvalidTarget)?;
    let client = Client::builder().no_proxy().redirect(Policy::none())
        .resolve(host, address).connect_timeout(Duration::from_secs(3))
        .timeout(Duration::from_secs(10)).pool_max_idle_per_host(0)
        .build().map_err(|_| Error::Network)?;
    let mut response = client.get(url.clone()).header("Accept-Encoding", "identity")
        .header("User-Agent", "AramoEngine/0.1 (experimental low-impact checks)")
        .send().await.map_err(|_| Error::Network)?;
    if response.remote_addr().map(|a| a.ip()) != Some(address.ip()) { return Err(Error::BlockedAddress); }
    if response.headers().iter().map(|(k,v)| k.as_str().len()+v.as_bytes().len()).sum::<usize>() > MAX_HEADERS {
        return Err(Error::Headers);
    }
    let status = response.status().as_u16();
    let location = response.headers().get("location").map(|v| v.to_str().map(str::to_owned))
        .transpose().map_err(|_| Error::InvalidTarget)?;
    if matches!(status, 301|302|303|307|308) {
        return Ok(Response { status, location, bytes: 0, truncated: false });
    }
    let mut bytes = 0;
    while let Some(chunk) = response.chunk().await.map_err(|_| Error::Network)? {
        if chunk.len() > MAX_BODY - bytes {
            return Ok(Response {status, location, bytes: MAX_BODY, truncated: true});
        }
        bytes += chunk.len();
    }
    Ok(Response {status, location, bytes, truncated: false})
}

/// One check, at most four requests. Timeout includes DNS, redirects and body reads.
/// A valid public target is NOT proof of ownership: callers must authorize it separately.
pub async fn check(value: &str, deadline: Duration) -> Result<Observation, Error> {
    if deadline.is_zero() || deadline > Duration::from_secs(40) { return Err(Error::InvalidTarget); }
    let start = Instant::now();
    tokio::time::timeout(deadline, async {
        let mut url = target(value)?;
        for redirects in 0..=3 {
            let host = url.host_str().ok_or(Error::InvalidTarget)?;
            let addresses: Vec<_> = tokio::net::lookup_host((host, url.port_or_known_default().unwrap_or(0)))
                .await.map_err(|_| Error::Dns)?.take(33).collect();
            let address = validate_addresses(&addresses)?;
            let response = pinned(&url, address).await?;
            if matches!(response.status, 301|302|303|307|308) {
                let next = url.join(response.location.as_deref().ok_or(Error::InvalidTarget)?)
                    .map_err(|_| Error::InvalidTarget)?;
                url = target(next.as_str())?;
                continue;
            }
            return Ok(Observation {schema_version:1, status: response.status,
                elapsed_ms:start.elapsed().as_millis() as u64, redirects,
                body_bytes:response.bytes, truncated:response.truncated});
        }
        Err(Error::Redirects)
    }).await.map_err(|_| Error::Timeout)?
}

#[cfg(test)]
mod tests {
    use super::*;
    use tokio::{io::{AsyncReadExt, AsyncWriteExt}, net::TcpListener};
    #[test]
    fn rejects_unsafe_urls() {
        for value in ["file:///etc/passwd", "http://127.0.0.1", "http://2130706433", "http://[::1]",
          "https://example.com:8443", "https://user:pass@example.com", "https://example.com/#fragment",
          "http://host.internal", "http://localhost", "http://bad_name.com"] {
            assert!(target(value).is_err(), "{value}");
        }
        assert!(target("https://example.com/path").is_ok());
    }
    #[test]
    fn rejects_special_and_mixed_answers() {
        for ip in ["0.0.0.0", "10.1.2.3", "100.100.100.100", "127.0.0.1", "169.254.169.254",
          "172.16.0.1", "192.168.1.1", "192.0.2.1", "198.18.0.1", "198.51.100.1", "203.0.113.1", "224.0.0.1", "255.255.255.255"] {
            assert!(!public_v4(ip.parse().unwrap()), "{ip}");
        }
        assert!(validate_addresses(&["1.1.1.1:80".parse().unwrap(), "127.0.0.1:80".parse().unwrap()]).is_err());
        assert!(validate_addresses(&["[2606:4700:4700::1111]:80".parse().unwrap()]).is_err());
        assert!(validate_addresses(&["1.1.1.1:80".parse().unwrap()]).is_ok());
    }
    async fn fixture(reply: Vec<u8>) -> (SocketAddr, tokio::task::JoinHandle<()>) {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address = listener.local_addr().unwrap();
        let task = tokio::spawn(async move {
            let (mut socket, _) = listener.accept().await.unwrap();
            let mut request = vec![0;4096];
            let n = socket.read(&mut request).await.unwrap();
            assert!(String::from_utf8_lossy(&request[..n]).to_lowercase().contains("host: fixture.example"));
            let _ = socket.write_all(&reply).await;
        });
        (address, task)
    }
    #[tokio::test]
    async fn pins_ip_and_caps_response() {
        let mut data = b"HTTP/1.1 200 OK\r\nContent-Length: 70000\r\nConnection: close\r\n\r\n".to_vec();
        data.extend(vec![b'x';70000]);
        let (address, task) = fixture(data).await;
        let url = Url::parse(&format!("http://fixture.example:{}/",address.port())).unwrap();
        let result = pinned(&url,address).await.unwrap();
        assert_eq!(result.status,200); assert_eq!(result.bytes,MAX_BODY); assert!(result.truncated);
        task.await.unwrap();
    }
    #[tokio::test]
    async fn never_follows_redirect_automatically() {
        let (address,task) = fixture(b"HTTP/1.1 302 Found\r\nLocation: http://169.254.169.254/\r\nContent-Length: 0\r\n\r\n".to_vec()).await;
        let url = Url::parse(&format!("http://fixture.example:{}/",address.port())).unwrap();
        let result = pinned(&url,address).await.unwrap();
        assert_eq!(result.status,302); assert!(target(result.location.as_deref().unwrap()).is_err());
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
        assert!(tokio::time::timeout(Duration::from_millis(50), pinned(&url, address)).await.is_err());
        server.abort();
        let _ = server.await;
    }
    #[tokio::test]
    async fn public_api_rejects_local_targets_before_connecting() {
        assert_eq!(check("http://127.0.0.1/", Duration::from_secs(1)).await.unwrap_err(), Error::InvalidTarget);
        assert_eq!(check("https://example.com/", Duration::ZERO).await.unwrap_err(), Error::InvalidTarget);
    }

}
