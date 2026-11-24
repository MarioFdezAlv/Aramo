#!/bin/sh
# Fail closed: if any firewall setup fails, the scanner never starts.
set -eu
iptables -F OUTPUT
iptables -P OUTPUT DROP
iptables -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
iptables -A OUTPUT -o lo -j ACCEPT
for network in 0.0.0.0/8 10.0.0.0/8 100.64.0.0/10 127.0.0.0/8 169.254.0.0/16 172.16.0.0/12 192.0.0.0/24 192.0.2.0/24 192.168.0.0/16 198.18.0.0/15 198.51.100.0/24 203.0.113.0/24 224.0.0.0/4 240.0.0.0/4; do
  iptables -A OUTPUT -d "$network" -j REJECT
done
for resolver in 1.1.1.1 1.0.0.1; do
  iptables -A OUTPUT -d "$resolver" -p udp --dport 53 -j ACCEPT
  iptables -A OUTPUT -d "$resolver" -p tcp --dport 53 -j ACCEPT
done
iptables -A OUTPUT -p tcp -m multiport --dports 80,443 -j ACCEPT
# IPv6 is disabled in Compose at namespace level, independently of application validation.
# No NET_ADMIN/root capabilities remain in the process that parses remote responses.
exec setpriv --reuid=10001 --regid=10001 --clear-groups --bounding-set=-all --inh-caps=-all --ambient-caps=-all python -m scanners.server
