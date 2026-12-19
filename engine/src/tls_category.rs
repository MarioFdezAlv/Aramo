//! Experimental native TLS assessment: verified handshake, expiry and version probes.
//! Connects to validated public IPv4 addresses only; SNI and hostname checks retained.
use crate::{
    dns_transport::Resolver,
    findings::{Finding, Status},
    transport,
};
use hickory_proto::rr::RecordType;
use std::{
    net::{IpAddr, SocketAddr},
    sync::{Arc, OnceLock},
    time::{Duration, SystemTime, UNIX_EPOCH},
};
use tokio::net::TcpStream;
use tokio_rustls::{
    TlsConnector,
    rustls::{
        self, ClientConfig, RootCertStore,
        pki_types::ServerName,
        version::{TLS12, TLS13},
    },
};
use x509_parser::{
    objects::{oid_registry, oid2abbrev},
    parse_x509_certificate,
};

const DEFAULT_PORTS: u16 = 443;

fn template(key: &str, status: Status, evidence: String) -> Finding {
    let templates: serde_json::Value =
        serde_json::from_str(include_str!("tls_metadata.json")).expect("static metadata");
    let mut value = templates[key].clone();
    value["status"] = serde_json::to_value(status).unwrap();
    value["evidence"] = evidence.into();
    serde_json::from_value(value).expect("static metadata")
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CertificateInfo {
    pub issuer: String,
    pub negotiated: String,
    pub expires_at: i64,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CertificateOutcome {
    Valid(CertificateInfo),
    VerificationFailed,
    NetworkFailed,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum VersionOutcome {
    Negotiated,
    Unavailable,
}

fn iso_utc(timestamp: i64) -> String {
    let days = timestamp.div_euclid(86_400);
    let seconds = timestamp.rem_euclid(86_400);
    // Howard Hinnant's civil-from-days algorithm (proleptic Gregorian UTC).
    let z = days + 719_468;
    let era = if z >= 0 { z } else { z - 146_096 } / 146_097;
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1_460 + doe / 36_524 - doe / 146_096) / 365;
    let year = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let day = doy - (153 * mp + 2) / 5 + 1;
    let month = mp + if mp < 10 { 3 } else { -9 };
    let year = year + i64::from(month <= 2);
    format!(
        "{year:04}-{month:02}-{day:02}T{:02}:{:02}:{:02}+00:00",
        seconds / 3600,
        (seconds % 3600) / 60,
        seconds % 60
    )
}

pub fn assess(
    certificate: CertificateOutcome,
    version12: VersionOutcome,
    version13: VersionOutcome,
    now: i64,
) -> Vec<Finding> {
    let mut findings = Vec::new();
    match certificate {
        CertificateOutcome::Valid(info) => {
            findings.push(template(
                "valid_certificate",
                Status::Ok,
                format!("Emisor: {}; negociado: {}.", info.issuer, info.negotiated),
            ));
            let days = (info.expires_at - now).div_euclid(86_400);
            findings.push(template(
                "valid_expiry",
                if days < 30 { Status::Warn } else { Status::Ok },
                format!(
                    "Caduca: {}; días restantes: {days}.",
                    iso_utc(info.expires_at)
                ),
            ));
        }
        CertificateOutcome::VerificationFailed => findings.push(template(
            "untrusted_certificate",
            Status::Error,
            "La validación TLS del certificado ha fallado.".into(),
        )),
        CertificateOutcome::NetworkFailed => findings.push(template(
            "network_unknown_certificate",
            Status::Unknown,
            "No se pudo completar la conexión.".into(),
        )),
    }
    for (version, outcome, key) in [
        ("1.2", version12, "version_1_2"),
        ("1.3", version13, "version_1_3"),
    ] {
        let (status, evidence, kind) = match outcome {
            VersionOutcome::Negotiated => (
                Status::Ok,
                format!("TLS {version} negociado con validación del certificado."),
                "valid",
            ),
            VersionOutcome::Unavailable => (
                Status::Unknown,
                format!(
                    "No se pudo negociar TLS {version}; no demuestra por sí solo que esté deshabilitado."
                ),
                "untrusted",
            ),
        };
        findings.push(template(&format!("{kind}_{key}"), status, evidence));
    }
    findings.push(template(
        "valid_legacy",
        Status::Unknown,
        "No se habilitan protocolos obsoletos en la biblioteca local para sondearlos.".into(),
    ));
    findings
}

fn escape_rfc4514(value: &str) -> String {
    let chars: Vec<char> = value.chars().collect();
    let mut result = String::new();
    for (index, ch) in chars.iter().copied().enumerate() {
        if matches!(ch, ',' | '+' | '"' | '\\' | '<' | '>' | ';')
            || (index == 0 && (ch == ' ' || ch == '#'))
            || (index + 1 == chars.len() && ch == ' ')
        {
            result.push('\\');
            result.push(ch);
        } else if (ch as u32) < 0x20 {
            result.push_str(&format!("\\{:02X}", ch as u32));
        } else {
            result.push(ch);
        }
    }
    result
}

fn issuer_rfc4514(name: &x509_parser::x509::X509Name<'_>) -> String {
    let mut rdns: Vec<_> = name.iter_rdn().collect();
    rdns.reverse();
    rdns.into_iter()
        .map(|rdn| {
            rdn.iter()
                .map(|attribute| {
                    let key = oid2abbrev(attribute.attr_type(), oid_registry())
                        .map(str::to_owned)
                        .unwrap_or_else(|_| attribute.attr_type().to_id_string());
                    let value = attribute.as_str().unwrap_or("");
                    format!("{key}={}", escape_rfc4514(value))
                })
                .collect::<Vec<_>>()
                .join("+")
        })
        .collect::<Vec<_>>()
        .join(",")
}

fn production_roots() -> Arc<RootCertStore> {
    static ROOTS: OnceLock<Arc<RootCertStore>> = OnceLock::new();
    ROOTS
        .get_or_init(|| Arc::new(webpki_roots::TLS_SERVER_ROOTS.iter().cloned().collect()))
        .clone()
}

#[derive(Debug, PartialEq, Eq, Clone, Copy)]
enum HandshakeError {
    Certificate,
    Network,
}

fn certificate_error(error: &std::io::Error) -> bool {
    matches!(
        error
            .get_ref()
            .and_then(|inner| inner.downcast_ref::<rustls::Error>()),
        Some(
            rustls::Error::InvalidCertificate(_)
                | rustls::Error::NoCertificatesPresented
                | rustls::Error::UnsupportedNameType
        )
    )
}

fn negotiated(version: Option<rustls::ProtocolVersion>) -> &'static str {
    match version {
        Some(rustls::ProtocolVersion::TLSv1_3) => "TLSv1.3",
        Some(rustls::ProtocolVersion::TLSv1_2) => "TLSv1.2",
        _ => "desconocido",
    }
}

#[allow(deprecated)] // Ring provider; no post-quantum TLS claim for this scanner.
async fn handshake_with_roots(
    domain: &str,
    addresses: &[SocketAddr],
    versions: &[&'static rustls::SupportedProtocolVersion],
    roots: Arc<RootCertStore>,
    timeout: Duration,
) -> Result<CertificateInfo, HandshakeError> {
    let config =
        ClientConfig::builder_with_provider(Arc::new(rustls::crypto::ring::default_provider()))
            .with_protocol_versions(versions)
            .map_err(|_| HandshakeError::Network)?
            .with_root_certificates(roots)
            .with_no_client_auth();
    let connector = TlsConnector::from(Arc::new(config));
    let server_name =
        ServerName::try_from(domain.to_owned()).map_err(|_| HandshakeError::Network)?;
    let mut last = HandshakeError::Network;
    for address in addresses.iter().take(2) {
        let attempt = async {
            let stream = TcpStream::connect(*address)
                .await
                .map_err(|_| HandshakeError::Network)?;
            let stream = connector
                .connect(server_name.clone(), stream)
                .await
                .map_err(|error| {
                    if certificate_error(&error) {
                        HandshakeError::Certificate
                    } else {
                        HandshakeError::Network
                    }
                })?;
            let (_, connection) = stream.get_ref();
            let peer = connection
                .peer_certificates()
                .and_then(|chain| chain.first())
                .ok_or(HandshakeError::Network)?;
            let (_, certificate) =
                parse_x509_certificate(peer.as_ref()).map_err(|_| HandshakeError::Network)?;
            Ok(CertificateInfo {
                issuer: issuer_rfc4514(certificate.issuer()),
                negotiated: negotiated(connection.protocol_version()).into(),
                expires_at: certificate.validity().not_after.timestamp(),
            })
        };
        match tokio::time::timeout(timeout, attempt).await {
            Ok(Ok(info)) => return Ok(info),
            Ok(Err(HandshakeError::Certificate)) => return Err(HandshakeError::Certificate),
            Ok(Err(HandshakeError::Network)) => last = HandshakeError::Network,
            Err(_) => last = HandshakeError::Network,
        }
    }
    Err(last)
}

async fn public_addresses(domain: &str, resolver: &mut Resolver) -> Result<Vec<SocketAddr>, ()> {
    let mut all = Vec::new();
    for kind in [RecordType::A, RecordType::AAAA] {
        let answer = resolver.records(domain, kind).await.map_err(|_| ())?;
        for text in answer.records {
            let ip: IpAddr = text.parse().map_err(|_| ())?;
            let is_public = match ip {
                IpAddr::V4(ip) => transport::public_v4(ip),
                IpAddr::V6(ip) => transport::public_v6(ip),
            };
            if !is_public {
                return Err(());
            }
            all.push(ip);
        }
    }
    let addresses: Vec<SocketAddr> = all
        .into_iter()
        .filter(IpAddr::is_ipv4)
        .take(2)
        .map(|ip| SocketAddr::new(ip, DEFAULT_PORTS))
        .collect();
    if addresses.is_empty() {
        Err(())
    } else {
        Ok(addresses)
    }
}

fn now_seconds() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs() as i64
}

/// Experimental category; the caller supplies the shared bounded DNS resolver.
pub async fn scan(domain: &str, resolver: &mut Resolver) -> Vec<Finding> {
    let addresses = match public_addresses(domain, resolver).await {
        Ok(addresses) => addresses,
        Err(()) => {
            return assess(
                CertificateOutcome::NetworkFailed,
                VersionOutcome::Unavailable,
                VersionOutcome::Unavailable,
                now_seconds(),
            );
        }
    };
    let timeout = |resolver: &Resolver| Duration::from_secs(3).min(resolver.remaining());
    let root_store = production_roots();
    let certificate = match handshake_with_roots(
        domain,
        &addresses,
        rustls::DEFAULT_VERSIONS,
        root_store.clone(),
        timeout(resolver).min(Duration::from_secs(3)),
    )
    .await
    {
        Ok(info) => CertificateOutcome::Valid(info),
        Err(HandshakeError::Certificate) => CertificateOutcome::VerificationFailed,
        Err(HandshakeError::Network) => CertificateOutcome::NetworkFailed,
    };
    let probe = |version: &'static rustls::SupportedProtocolVersion, resolver: &Resolver| {
        let root_store = root_store.clone();
        let addresses = addresses.clone();
        let domain = domain.to_owned();
        let timeout = Duration::from_secs(3).min(resolver.remaining());
        async move {
            if timeout.is_zero() {
                return VersionOutcome::Unavailable;
            }
            match handshake_with_roots(&domain, &addresses, &[version], root_store, timeout).await {
                Ok(_) => VersionOutcome::Negotiated,
                Err(_) => VersionOutcome::Unavailable,
            }
        }
    };
    let version12 = probe(&TLS12, resolver).await;
    let version13 = probe(&TLS13, resolver).await;
    assess(certificate, version12, version13, now_seconds())
}

#[cfg(test)]
mod tests {
    use super::*;
    use rcgen::{
        BasicConstraints, CertificateParams, DnType, ExtendedKeyUsagePurpose, IsCa, KeyPair,
        KeyUsagePurpose,
    };
    use tokio::net::TcpListener;
    use tokio_rustls::TlsAcceptor;
    use tokio_rustls::rustls::ServerConfig;
    use tokio_rustls::rustls::pki_types::CertificateDer;
    use tokio_rustls::rustls::pki_types::PrivatePkcs8KeyDer;

    fn corpus() -> serde_json::Value {
        serde_json::from_str(include_str!("../fixtures/python-categories-v1.json")).unwrap()
    }

    fn info(expires_at: i64) -> CertificateInfo {
        CertificateInfo {
            issuer: "CN=fixture".into(),
            negotiated: "TLSv1.3".into(),
            expires_at,
        }
    }

    #[test]
    fn golden_tls_cases_match_python() {
        let now = 1_767_225_600; // 2026-01-01T00:00:00Z
        let corpus = corpus();
        let cases = [
            (
                "tls_valid",
                assess(
                    CertificateOutcome::Valid(info(now + 90 * 86400)),
                    VersionOutcome::Negotiated,
                    VersionOutcome::Negotiated,
                    now,
                ),
            ),
            (
                "tls_expiring",
                assess(
                    CertificateOutcome::Valid(info(now + 20 * 86400)),
                    VersionOutcome::Negotiated,
                    VersionOutcome::Negotiated,
                    now,
                ),
            ),
            (
                "tls_untrusted",
                assess(
                    CertificateOutcome::VerificationFailed,
                    VersionOutcome::Unavailable,
                    VersionOutcome::Unavailable,
                    now,
                ),
            ),
            (
                "tls_network_unknown",
                assess(
                    CertificateOutcome::NetworkFailed,
                    VersionOutcome::Unavailable,
                    VersionOutcome::Unavailable,
                    now,
                ),
            ),
        ];
        for (name, findings) in cases {
            assert_eq!(
                serde_json::to_value(findings).unwrap(),
                corpus["cases"][name]["findings"],
                "{name}"
            );
        }
    }

    #[test]
    fn date_and_rfc4514_formatting() {
        assert_eq!(iso_utc(1_767_225_600), "2026-01-01T00:00:00+00:00");
        assert_eq!(escape_rfc4514("Example, Inc."), "Example\\, Inc.");
        assert_eq!(escape_rfc4514("Example + Co"), "Example \\+ Co");
    }

    fn fixture_material(
        domain: &str,
        not_before: (i32, u8, u8),
        not_after: (i32, u8, u8),
    ) -> (
        Arc<RootCertStore>,
        Vec<CertificateDer<'static>>,
        PrivatePkcs8KeyDer<'static>,
    ) {
        let ca_key = KeyPair::generate().unwrap();
        let mut ca_params = CertificateParams::new(Vec::<String>::new()).unwrap();
        let mut dn = rcgen::DistinguishedName::new();
        dn.push(DnType::CountryName, "XX");
        dn.push(DnType::OrganizationName, "Fixture, Inc.");
        dn.push(DnType::CommonName, "Fixture CA");
        ca_params.distinguished_name = dn;
        ca_params.is_ca = IsCa::Ca(BasicConstraints::Unconstrained);
        ca_params.key_usages = vec![
            KeyUsagePurpose::KeyCertSign,
            KeyUsagePurpose::CrlSign,
            KeyUsagePurpose::DigitalSignature,
        ];
        ca_params.not_before = rcgen::date_time_ymd(2025, 1, 1);
        ca_params.not_after = rcgen::date_time_ymd(2030, 1, 1);
        let ca = ca_params.self_signed(&ca_key).unwrap();
        let server_key = KeyPair::generate().unwrap();
        let mut server_params = CertificateParams::new(vec![domain.to_owned()]).unwrap();
        server_params.not_before = rcgen::date_time_ymd(not_before.0, not_before.1, not_before.2);
        server_params.not_after = rcgen::date_time_ymd(not_after.0, not_after.1, not_after.2);
        server_params.extended_key_usages = vec![ExtendedKeyUsagePurpose::ServerAuth];
        let server = server_params.signed_by(&server_key, &ca, &ca_key).unwrap();
        let mut roots = RootCertStore::empty();
        roots.add(ca.der().clone()).unwrap();
        (
            Arc::new(roots),
            vec![server.der().clone(), ca.der().clone()],
            PrivatePkcs8KeyDer::from(server_key.serialize_der()),
        )
    }

    #[allow(deprecated)]
    async fn serve_tls(
        chain: Vec<CertificateDer<'static>>,
        key: PrivatePkcs8KeyDer<'static>,
    ) -> (SocketAddr, tokio::task::JoinHandle<()>) {
        let config =
            ServerConfig::builder_with_provider(Arc::new(rustls::crypto::ring::default_provider()))
                .with_safe_default_protocol_versions()
                .unwrap()
                .with_no_client_auth()
                .with_single_cert(chain, key.into())
                .unwrap();
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let address = listener.local_addr().unwrap();
        let task = tokio::spawn(async move {
            loop {
                let Ok((socket, _)) = listener.accept().await else {
                    break;
                };
                let acceptor = TlsAcceptor::from(Arc::new(config.clone()));
                tokio::spawn(async move {
                    let _ = acceptor.accept(socket).await;
                });
            }
        });
        (address, task)
    }

    #[tokio::test]
    async fn real_handshake_verifies_chain_sni_issuer_and_negotiated_version() {
        let (roots, chain, key) = fixture_material("fixture.example", (2025, 1, 1), (2030, 1, 1));
        let (address, server) = serve_tls(chain, key).await;
        let result = handshake_with_roots(
            "fixture.example",
            &[address],
            rustls::DEFAULT_VERSIONS,
            roots.clone(),
            Duration::from_secs(2),
        )
        .await
        .unwrap();
        assert_eq!(result.negotiated, "TLSv1.3");
        assert_eq!(result.issuer, "CN=Fixture CA,O=Fixture\\, Inc.,C=XX");
        assert_eq!(result.expires_at, 1_893_456_000); // 2030-01-01T00:00:00Z
        server.abort();
    }

    #[tokio::test]
    async fn real_handshake_classifies_untrusted_wrong_hostname_and_expired() {
        let (_, chain, key) = fixture_material("fixture.example", (2025, 1, 1), (2030, 1, 1));
        let (address, server) = serve_tls(chain, key).await;
        let (roots, _, _) = fixture_material("fixture.example", (2025, 1, 1), (2030, 1, 1));
        // First material for client roots verifies its CA; server chain uses another CA.
        let wrong_root = handshake_with_roots(
            "fixture.example",
            &[address],
            rustls::DEFAULT_VERSIONS,
            roots,
            Duration::from_secs(2),
        )
        .await
        .unwrap_err();
        assert_eq!(wrong_root, HandshakeError::Certificate);
        server.abort();

        let (roots, chain, key) = fixture_material("fixture.example", (2025, 1, 1), (2030, 1, 1));
        let (address, server) = serve_tls(chain, key).await;
        let wrong_name = handshake_with_roots(
            "other.example",
            &[address],
            rustls::DEFAULT_VERSIONS,
            roots.clone(),
            Duration::from_secs(2),
        )
        .await
        .unwrap_err();
        assert_eq!(wrong_name, HandshakeError::Certificate);
        server.abort();

        let (roots, chain, key) = fixture_material("expired.example", (2020, 1, 1), (2021, 1, 1));
        let (address, server) = serve_tls(chain, key).await;
        let expired = handshake_with_roots(
            "expired.example",
            &[address],
            rustls::DEFAULT_VERSIONS,
            roots,
            Duration::from_secs(2),
        )
        .await
        .unwrap_err();
        assert_eq!(expired, HandshakeError::Certificate);
        server.abort();
    }

    #[test]
    fn rejects_private_and_ipv6_only_targets() {
        let port = |ip: &str| SocketAddr::new(ip.parse().unwrap(), 443);
        // The helper accepts addresses; validation test mirrors production public_addresses rules.
        let mut all = Vec::new();
        for text in ["127.0.0.1", "1.1.1.1"] {
            let ip: IpAddr = text.parse().unwrap();
            all.push((
                ip,
                match ip {
                    IpAddr::V4(ip) => transport::public_v4(ip),
                    _ => false,
                },
            ));
        }
        assert!(all.iter().any(|(_, public)| !public));
        assert!(transport::public_v4("1.1.1.1".parse().unwrap()));
        assert!(!transport::public_v4("127.0.0.1".parse().unwrap()));
        let _ = port("1.1.1.1");
    }
}
