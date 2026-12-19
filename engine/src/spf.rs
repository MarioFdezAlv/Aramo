//! Bounded static SPF analysis, not a sender/message-specific SPF evaluator.
use serde::Serialize;
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::LazyLock,
};

static MODIFIER: LazyLock<regex::Regex> =
    LazyLock::new(|| regex::Regex::new(r"^[A-Za-z][A-Za-z0-9_.-]*$").unwrap());
static ADDRESS: LazyLock<regex::Regex> = LazyLock::new(|| {
    regex::Regex::new(r"^(a|mx)(?::([^/]+))?(?:/([0-9]+))?(?://([0-9]+))?$").unwrap()
});

#[derive(Debug, PartialEq, Eq)]
pub enum Error {
    NeedDns(String),
    Invalid(String),
    Dns(String),
}
fn invalid(message: &str) -> Error {
    Error::Invalid(message.into())
}

pub type Cache = BTreeMap<String, Result<Vec<String>, String>>;
#[derive(Debug, Serialize)]
pub struct Analysis(pub String, pub usize, pub Vec<String>, pub Vec<String>);

fn dns_name(value: &str) -> Result<String, Error> {
    let value = value.trim().trim_end_matches('.').to_lowercase();
    let checked = value.replace('_', "a");
    let labels: Vec<_> = checked.split('.').collect();
    let suffix = labels.last().copied().unwrap_or("");
    if checked.len() > 253
        || labels.len() < 2
        || !(suffix.len() >= 2 && suffix.bytes().all(|c| c.is_ascii_lowercase())
            || suffix.starts_with("xn--"))
        || labels.iter().any(|label| {
            label.is_empty()
                || label.len() > 63
                || label.starts_with('-')
                || label.ends_with('-')
                || !label
                    .bytes()
                    .all(|c| c.is_ascii_alphanumeric() || c == b'-')
        })
    {
        return Err(invalid("Dominio no válido."));
    }
    if ["local", "localhost", "internal", "test", "invalid", "onion"].contains(&suffix) {
        return Err(invalid("Los dominios internos no están permitidos."));
    }
    Ok(value)
}
fn network(value: &str, kind: &str) -> Result<ipnet::IpNet, Error> {
    let value = if value.contains('/') {
        value.to_owned()
    } else {
        format!("{value}/{}", if kind == "ip4" { 32 } else { 128 })
    };
    let net: ipnet::IpNet = value
        .parse()
        .map_err(|_| invalid("Red IP no válida en SPF."))?;
    if matches!(net, ipnet::IpNet::V4(_)) != (kind == "ip4") {
        return Err(invalid("Red IP no válida en SPF."));
    }
    Ok(net)
}
fn validate(term: &str, warnings: &mut BTreeSet<String>) -> Result<(), Error> {
    let token = term.trim_start_matches(['+', '-', '~', '?']);
    let bytes = term.as_bytes();
    if token.is_empty()
        || bytes.len() > 1 && b"+-~?".contains(&bytes[0]) && b"+-~?".contains(&bytes[1])
    {
        return Err(invalid("Calificador SPF no válido."));
    }
    if let Some((key, value)) = token.split_once('=') {
        if b"+-~?".contains(&bytes[0]) || !MODIFIER.is_match(key) || value.is_empty() {
            return Err(invalid("Modificador SPF no válido."));
        }
        if ["redirect", "exp"].contains(&key) && !value.contains('%') {
            dns_name(value)?;
        }
        return Ok(());
    }
    let kind = token.split([':', '/']).next().unwrap();
    match kind {
        "all" if token != "all" => return Err(invalid("Sintaxis all no válida.")),
        "include" | "exists" => {
            let target = token
                .split_once(':')
                .map(|(_, v)| v)
                .filter(|v| !v.is_empty())
                .ok_or_else(|| invalid("Mecanismo SPF sin dominio."))?;
            if !target.contains('%') {
                dns_name(target)?;
            }
        }
        "a" | "mx" => {
            let captures = ADDRESS
                .captures(token)
                .ok_or_else(|| invalid("Sintaxis o prefijo CIDR SPF inválido."))?;
            for (index, max) in [(3, 32), (4, 128)] {
                if captures
                    .get(index)
                    .is_some_and(|v| v.as_str().parse::<u32>().unwrap_or(u32::MAX) > max)
                {
                    return Err(invalid("Sintaxis o prefijo CIDR SPF inválido."));
                }
            }
            if let Some(target) = captures.get(2).filter(|v| !v.as_str().contains('%')) {
                dns_name(target.as_str())?;
            }
        }
        "ptr" => {
            if token.contains('/') || token.ends_with(':') {
                return Err(invalid("Sintaxis ptr no válida."));
            }
            if let Some((_, target)) = token.split_once(':').filter(|_| !token.contains('%')) {
                dns_name(target)?;
            }
            warnings
                .insert("El mecanismo ptr está desaconsejado por su coste y fiabilidad.".into());
        }
        "ip4" | "ip6" => {
            network(token.split_once(':').map(|(_, v)| v).unwrap_or(""), kind)?;
        }
        "all" => {}
        _ => return Err(invalid("Mecanismo SPF desconocido.")),
    }
    Ok(())
}
#[derive(Default)]
struct State {
    count: usize,
    warnings: BTreeSet<String>,
    unresolved: BTreeSet<String>,
}
impl State {
    fn walk(
        &mut self,
        host: &str,
        stack: &BTreeSet<String>,
        cache: &Cache,
    ) -> Result<String, Error> {
        if stack.contains(host) {
            return Err(invalid("Ciclo en include/redirect SPF."));
        }
        let values = cache
            .get(host)
            .ok_or_else(|| Error::NeedDns(host.into()))?
            .as_ref()
            .map_err(|e| Error::Dns(e.clone()))?;
        let records: Vec<_> = values
            .iter()
            .filter(|v| v.to_lowercase().starts_with("v=spf1"))
            .collect();
        if records.len() != 1 {
            return Err(invalid(
                "Se necesita exactamente un registro SPF por dominio referenciado.",
            ));
        }
        let terms: Vec<_> = records[0].split_whitespace().collect();
        if terms.first() != Some(&"v=spf1") {
            return Err(invalid("Versión SPF no válida."));
        }
        for term in &terms[1..] {
            validate(term, &mut self.warnings)?;
        }
        let mut modifiers = BTreeSet::new();
        for (index, term) in terms[1..].iter().enumerate() {
            let qualifier = term.chars().next().unwrap();
            let token = if "+-~?".contains(qualifier) {
                &term[1..]
            } else {
                term
            };
            let (kind, target) = if let Some((kind, target)) = token.split_once('=') {
                if !modifiers.insert(kind) {
                    return Err(invalid("Modificador SPF repetido."));
                }
                if kind != "redirect"
                    || terms[1..]
                        .iter()
                        .any(|t| t.trim_start_matches(['+', '-', '~', '?']) == "all")
                {
                    continue;
                }
                (kind, target)
            } else {
                (
                    token.split([':', '/']).next().unwrap(),
                    token.split_once(':').map(|(_, v)| v).unwrap_or(host),
                )
            };
            if kind == "all" {
                if !"-~".contains(qualifier) {
                    self.warnings
                        .insert("Política all permisiva o neutral.".into());
                }
                if qualifier == '~' {
                    self.warnings.insert(
                        "Softfail (~all): política transitoria, no rechazo estricto.".into(),
                    );
                }
                if index < terms.len() - 2 {
                    self.warnings
                        .insert("Hay mecanismos posteriores a all que nunca se evalúan.".into());
                }
                break;
            }
            if ["ip4", "ip6"].contains(&kind) && network(target, kind)?.prefix_len() == 0 {
                self.warnings
                    .insert("SPF autoriza una red que abarca todas las direcciones.".into());
            }
            if ["a", "mx", "ptr", "exists", "include", "redirect"].contains(&kind) {
                self.count += 1;
                if self.count > 10 {
                    return Err(invalid(
                        "El recorrido estático supera el límite de 10 términos con consultas DNS.",
                    ));
                }
            }
            if target.contains('%') {
                self.unresolved
                    .insert("Macros SPF: necesitan contexto de un mensaje real.".into());
                continue;
            }
            if ["include", "redirect"].contains(&kind) {
                let mut next = stack.clone();
                next.insert(host.into());
                self.walk(&dns_name(target)?, &next, cache)?;
            }
            if ["a", "mx", "ptr", "exists"].contains(&kind) {
                self.unresolved.insert("a/mx/ptr/exists: las consultas efectivas dependen del emisor; no se evalúa un mensaje.".into());
            }
        }
        Ok(records[0].clone())
    }
}
pub fn analyze(domain: &str, cache: &Cache) -> Result<Analysis, Error> {
    let mut state = State::default();
    let record = state.walk(domain, &BTreeSet::new(), cache)?;
    Ok(Analysis(
        record,
        state.count,
        state.warnings.into_iter().collect(),
        state.unresolved.into_iter().collect(),
    ))
}

/// Resolve only names requested by the bounded traversal; cached answers are reused.
pub async fn analyze_live(
    domain: &str,
    resolver: &mut crate::dns_transport::Resolver,
) -> Result<Analysis, Error> {
    analyze_live_with(domain, Cache::new(), resolver).await
}

pub async fn analyze_live_with(
    domain: &str,
    mut cache: Cache,
    resolver: &mut crate::dns_transport::Resolver,
) -> Result<Analysis, Error> {
    for _ in 0..60 {
        match analyze(domain, &cache) {
            Err(Error::NeedDns(name)) => {
                let answer = resolver
                    .records(&name, hickory_proto::rr::RecordType::TXT)
                    .await
                    .map(|a| a.records)
                    .map_err(|_| {
                        "La consulta DNS no pudo completarse; no equivale a registro ausente."
                            .into()
                    });
                cache.insert(name, answer);
            }
            result => return result,
        }
    }
    Err(Error::Dns("Presupuesto de consultas agotado.".into()))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn bounded_recursion_and_underscores() {
        let mut cache = Cache::new();
        cache.insert(
            "example.com".into(),
            Ok(vec!["v=spf1 include:_spf.example.com -all".into()]),
        );
        cache.insert(
            "_spf.example.com".into(),
            Ok(vec!["v=spf1 ip4:192.0.2.0/24 -all".into()]),
        );
        assert_eq!(analyze("example.com", &cache).unwrap().1, 1);
        cache.insert(
            "_spf.example.com".into(),
            Ok(vec!["v=spf1 include:example.com -all".into()]),
        );
        assert_eq!(
            analyze("example.com", &cache).unwrap_err(),
            invalid("Ciclo en include/redirect SPF.")
        );
    }
    #[test]
    fn validates_after_all_and_rejects_internal_names() {
        for term in ["nonsense", "include:host.local", "a/99", "ip6:1.1.1.1"] {
            let cache = BTreeMap::from([(
                "example.com".into(),
                Ok(vec![format!("v=spf1 -all {term}")]),
            )]);
            assert!(matches!(
                analyze("example.com", &cache),
                Err(Error::Invalid(_))
            ));
        }
    }
}
