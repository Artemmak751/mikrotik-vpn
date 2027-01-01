#!/usr/bin/env python3
"""Собирает ips.rsc для MikroTik из локальных файлов и репозитория itdoginfo/allow-domains."""
import ipaddress
import re
import sys
import urllib.request
from pathlib import Path

LIST_NAME = "to-WG"
MARKER = "gh-ip"
MIN_PREFIXES = 500
TIMEOUT = "30d"

# Прямые ссылки на актуальные подсети из itdoginfo/allow-domains/Subnets
BASE_URL = "https://githubusercontent.com"
EXTERNAL_URLS = [
    f"{BASE_URL}/cloudflare.lst",
    f"{BASE_URL}/aws.lst",
    f"{BASE_URL}/digitalocean.lst",
    f"{BASE_URL}/discord.lst",
    f"{BASE_URL}/google.lst",
    f"{BASE_URL}/hetzner.lst",
    f"{BASE_URL}/meta.lst",
    f"{BASE_URL}/ovh.lst",
    f"{BASE_URL}/roblox.lst",
    f"{BASE_URL}/telegram.lst",
]

BYPASS = [ipaddress.ip_network(x) for x in (
    "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8",
    "169.254.0.0/16", "172.16.0.0/12", "192.168.0.0/16",
    "224.0.0.0/4", "240.0.0.0/4",
)]

def from_seed(path):
    text = path.read_text(encoding="utf-8", errors="ignore").replace("\\\n", "")
    out = []
    for line in text.splitlines():
        if f"list={LIST_NAME}" not in line:
            continue
        m = re.search(r"\baddress=([0-9./]+)", line)
        if m:
            out.append(m.group(1))
    return out

def parse_lines(text):
    out = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(line)
    return out

def from_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return parse_lines(resp.read().decode("utf-8", errors="ignore"))

raw = []

if Path("seed.rsc").exists():
    got = from_seed(Path("seed.rsc"))
    print(f"seed.rsc: {len(got)} записей")
    raw += got

if Path("ips.txt").exists():
    got = parse_lines(Path("ips.txt").read_text(encoding="utf-8", errors="ignore"))
    print(f"ips.txt: {len(got)} записей")
    raw += got

for url in EXTERNAL_URLS:
    try:
        got = from_url(url)
        print(f"URL {url.split('/')[-1]}: {len(got)} записей")
        raw += got
    except Exception as e:
        print(f"ОШИБКА загрузки {url}: {e}")

nets, bad = [], []
for s in raw:
    try:
        n = ipaddress.ip_network(s, strict=False)
    except ValueError:
        bad.append(s)
        continue
    if n.version != 4:
        continue
    if any(n.overlaps(b) for b in BYPASS):
        continue
    nets.append(n)

collapsed = list(ipaddress.collapse_addresses(nets))
print(f"ИТОГО после склейки: {len(nets)} -> {len(collapsed)}")

if len(collapsed) < MIN_PREFIXES:
    sys.exit(f"ОШИБКА: {len(collapsed)} префиксов, меньше {MIN_PREFIXES}. Публикация отменена.")

lines = [
    f':do {{ /ip firewall address-list add list={LIST_NAME} address={n} comment="{MARKER}" timeout={TIMEOUT} }} on-error={{}}'
    for n in collapsed
]
Path("ips.rsc").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
print("ips.rsc успешно записан")
