//! Manual live diagnostic for the experimental TLS category. Not a server.
use std::env;
#[tokio::main(flavor = "current_thread")]
async fn main() {
    let domain = env::args().nth(1).expect("domain");
    let mut resolver = aramo_engine::dns_transport::Resolver::new().expect("DNS client");
    let findings = aramo_engine::tls_category::scan(&domain, &mut resolver).await;
    println!("{}", serde_json::to_string(&findings).unwrap());
}
