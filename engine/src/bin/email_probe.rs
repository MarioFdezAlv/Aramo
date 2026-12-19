//! Manual live diagnostic for the experimental email category. Not a server.
use std::env;
#[tokio::main(flavor = "current_thread")]
async fn main() {
    let mut args = env::args().skip(1);
    let domain = args.next().expect("domain");
    let selector = args.next().unwrap_or_default();
    let findings = aramo_engine::email_category::scan(&domain, &selector, None).await;
    println!("{}", serde_json::to_string(&findings).unwrap());
}
