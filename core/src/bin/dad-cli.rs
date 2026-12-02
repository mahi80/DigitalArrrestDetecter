//! Minimal CLI: reads a transcript line-by-line from stdin (each line = one speech chunk)
//! and prints one JSON assessment per line.
//!
//!   cat call.txt | dad-cli            # streaming, JSON lines
//!   cat call.txt | dad-cli --summary  # final verdict only
//!   echo '{"amount":50000,"on_active_call":true,"caller_in_contacts":false}' | dad-cli --upi

use std::io::{self, BufRead, Read, Write};

use dad_core::{CallSession, PaymentContext, check_payment, embedded_rules};

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let stdout = io::stdout();
    let mut out = stdout.lock();

    if args.iter().any(|a| a == "--upi") {
        let mut buf = String::new();
        io::stdin().read_to_string(&mut buf).expect("read stdin");
        let ctx: PaymentContext = match serde_json::from_str(&buf) {
            Ok(c) => c,
            Err(e) => {
                eprintln!("invalid payment context json: {e}");
                std::process::exit(2);
            }
        };
        writeln!(out, "{}", serde_json::to_string_pretty(&check_payment(&ctx)).unwrap()).unwrap();
        return;
    }

    let summary = args.iter().any(|a| a == "--summary");
    let mut session = CallSession::new(embedded_rules());
    let mut last = None;
    for line in io::stdin().lock().lines() {
        let line = line.expect("read stdin");
        if line.trim().is_empty() {
            continue;
        }
        let a = session.feed(&line);
        if !summary {
            writeln!(out, "{}", serde_json::to_string(&a).unwrap()).unwrap();
        }
        last = Some(a);
    }
    if summary {
        match last {
            Some(a) => writeln!(out, "{}", serde_json::to_string_pretty(&a).unwrap()).unwrap(),
            None => eprintln!("no input"),
        }
    }
}
