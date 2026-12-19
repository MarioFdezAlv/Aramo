//! Private native scan RPC. Binds only the internal scanner network.
use std::{env, process::ExitCode};
use tokio::net::TcpListener;

#[tokio::main(worker_threads = 2)]
async fn main() -> ExitCode {
    let mut listen = "0.0.0.0:9000".to_owned();
    let mut args = env::args().skip(1);
    while let Some(argument) = args.next() {
        match argument.as_str() {
            "--healthcheck" => {
                return if aramo_engine::rpc::healthcheck().await {
                    ExitCode::SUCCESS
                } else {
                    ExitCode::FAILURE
                };
            }
            "--listen" => {
                let Some(value) = args.next() else {
                    eprintln!("--listen requires an address");
                    return ExitCode::FAILURE;
                };
                listen = value;
            }
            _ => {
                eprintln!("unknown option");
                return ExitCode::FAILURE;
            }
        }
    }
    let Ok(token) = env::var("SCANNER_TOKEN") else {
        eprintln!("SCANNER_TOKEN is required");
        return ExitCode::FAILURE;
    };
    if token.is_empty() {
        eprintln!("SCANNER_TOKEN must not be empty");
        return ExitCode::FAILURE;
    }
    let listener = match TcpListener::bind(&listen).await {
        Ok(listener) => listener,
        Err(error) => {
            eprintln!("scanner bind failed: {error}");
            return ExitCode::FAILURE;
        }
    };
    match aramo_engine::rpc::serve(listener, token).await {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("scanner service failed: {error}");
            ExitCode::FAILURE
        }
    }
}
