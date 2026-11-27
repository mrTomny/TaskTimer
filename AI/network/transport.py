# AI/network/transport.py
import socket
import httpx
import dns.message
import dns.rdatatype

_doh_patched = False

def get_doh_ips():
    """Получает IP-адреса Google API через DNS-over-HTTPS (DoH)."""
    DOH_URL = "https://xbox-dns.ru/dns-query"
    DOMAIN = "generativelanguage.googleapis.com"
    try:
        query = dns.message.make_query(DOMAIN, dns.rdatatype.A)
        wire_query = query.to_wire()
        headers = {
            "Content-Type": "application/dns-message",
            "Accept": "application/dns-message",
        }
        response = httpx.post(DOH_URL, content=wire_query, headers=headers, timeout=10)
        response.raise_for_status()
        dns_response = dns.message.from_wire(response.content)
        ipv4_addresses = []
        for answer in dns_response.answer:
            for item in answer:
                if item.rdtype == dns.rdatatype.A:
                    ipv4_addresses.append(item.address)
        return ipv4_addresses
    except Exception as e:
        print(f"[DoH] Ошибка получения IP: {e}")
        return []

def patch_dns_if_needed():
    """Подменяет DNS для обхода блокировки API Google."""
    global _doh_patched
    if _doh_patched:
        return
    
    doh_ips = get_doh_ips()
    if doh_ips:
        target_ip = doh_ips[0]
        print(f"[XBOX-DNS] Маршрут к Google API перенаправлен на -> {target_ip}")
        _orig_getaddrinfo = socket.getaddrinfo
        def patched_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
            if host == "generativelanguage.googleapis.com":
                return _orig_getaddrinfo(target_ip, port, family, type, proto, flags)
            return _orig_getaddrinfo(host, port, family, type, proto, flags)
        socket.getaddrinfo = patched_getaddrinfo
    else:
        print("[ВНИМАНИЕ] Не удалось получить IP через DoH.")
    
    _doh_patched = True