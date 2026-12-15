# DNS: the snapshot, the table the user enters, and proof on every nameserver

The agent writes the table and verifies the result. The user (or the domain's owner) enters it at the registrar or
DNS host. The agent never signs in to a registrar and never enters a credential or a security code.

## 1. Find every authoritative nameserver

A domain can be answered by several nameservers, sometimes from more than one provider (one real domain had eight,
from two). A record is live only when every one of them answers it. Ask the parent zone (the delegation) as well as
a resolver: a stale or mismatched delegation is exactly what a resolver hides.

```
# macOS, Linux, Git Bash, WSL
dig +short NS example.com
dig +norecurse NS example.com @$(dig +short NS com. | head -1)      # the delegation, from the TLD's server

# Windows PowerShell
Resolve-DnsName example.com -Type NS -DnsOnly | Where-Object Type -eq NS | ForEach-Object NameHost
nslookup -type=NS -norecurse example.com. a.gtld-servers.net        # the delegation (use the TLD's own server)
```

Merge the two lists. If the delegation adds a server the resolver did not list, it is still authoritative for some
visitors: ask it too.

## 2. The snapshot (before anything changes)

From **each** authoritative server, for each domain involved, read and save: A, AAAA, CNAME (www), MX, TXT, NS,
SOA, CAA, plus `_dmarc`, the DKIM selectors the mail provider uses (ask the owner, or read them from the provider's
admin page: they cannot be listed from outside), and any verification names.

`dig` ships with macOS, Linux and WSL, but not with Git Bash on Windows: there, use the PowerShell block.

```
for ns in ns1.example-dns.net ns2.example-dns.net; do
  for t in A AAAA MX TXT CAA NS SOA; do dig +noall +answer +norecurse $t example.com @$ns; done
  for name in www.example.com _dmarc.example.com selector1._domainkey.example.com; do
    for t in CNAME A AAAA TXT; do dig +noall +answer +norecurse $t $name @$ns; done
  done
done
```

`+noall +answer` keeps the full record (name, TTL, type, priority, value); `+norecurse` makes each server answer
from its own zone only. Replace `selector1` with each DKIM selector in use.

```powershell
foreach ($ns in 'ns1.example-dns.net','ns2.example-dns.net') {
  foreach ($t in 'A','AAAA','MX','TXT','NS','SOA') {
    Resolve-DnsName example.com -Type $t -Server $ns -DnsOnly -ErrorAction SilentlyContinue |
      Where-Object Type -eq $t |
      ForEach-Object { "$ns $t " + ($_.IPAddress, "$($_.Preference) $($_.NameExchange)".Trim(),
        ($_.Strings -join ''), $_.NameHost, $_.PrimaryServer | Where-Object { $_ } | Select-Object -First 1) } }
  foreach ($name in 'www.example.com','_dmarc.example.com','selector1._domainkey.example.com') {
    Resolve-DnsName $name -Server $ns -DnsOnly -ErrorAction SilentlyContinue |
      ForEach-Object { "$ns $name $($_.Type) " + ($_.NameHost, $_.IPAddress, ($_.Strings -join '') |
        Where-Object { $_ } | Select-Object -First 1) } }
  nslookup -type=CAA example.com $ns     # Resolve-DnsName -Type CAA fails on Windows PowerShell 5.1
}
```

Each MX line carries its priority (`10 mx1.example-mail.net`); a snapshot without priorities cannot prove MX is
unchanged. Save the output, dated, in the project's notes. It is the rollback. For a nameserver move, also ask the
owner for a full zone export from the current DNS host: lookups cannot list names nobody asked for.

## 3. The table

Read the "after" values from the new host for **this** domain (its domain settings page or CLI), never from
another project or another domain: hosts hand out project-specific targets.

```
Domain: example.com    DNS host: <registrar or DNS provider>    Read: <date, time>    TTL now: <ttl>

| Host | Type  | Before                       | After                             |
|------|-------|------------------------------|-----------------------------------|
| @    | A     | <old IPs, every one>         | <new host's A values, every one>  |
| @    | AAAA  | <old IPv6, or none>          | <new host's AAAA, or delete>      |
| www  | CNAME | <old target>                 | <new host's target for this domain> |
| @    | MX    | <every MX host and priority> | unchanged                         |
| @    | TXT   | <SPF and verification values> | unchanged (+ a verification TXT if owed) |
| @    | CAA   | <values, or none>            | unchanged, unless it blocks the new host's certificate authority |
```

Every MX row says **unchanged**, so the user sees it is left alone on purpose. A stray AAAA record pointing at the
old host is the classic half-switch: some visitors (IPv6) keep seeing the old site.

Hand it over with three lines: what changes (web records only), what must not be touched (MX, the mail provider's
records, the domain's renewal), and what to expect (some registrars email a security code first; the new host shows
the domain as misconfigured until the change propagates).

Registrar wizards: no "connect this domain to ..." button, no "replace all records", no "use recommended records".
Edit or add record by record. Write button names from the registrar's own help page on the day, and date them.

## 4. Proof (Gate 4.1)

Repeat the snapshot commands against every authoritative server. Pass: every server returns the new web records,
the MX hosts and priorities equal the snapshot, and nothing else changed by accident. Lowered TTLs make this
quick; until a server agrees, keep waiting rather than guessing. More than an hour of disagreement: stop, and the
user asks the registrar's support.

For a nameserver move, ask the **new** nameservers directly for MX before the switch, and after it check the
delegation from the TLD shows only the new servers.
