# Standalone SMTP setup for s1ms.org

Replace `YOUR_PUBLIC_IP` and any placeholder hostnames with your real values.

## Required DNS records

```
mail.s1ms.org.  A     YOUR_PUBLIC_IP
s1ms.org.       MX    10 mail.s1ms.org.
s1ms.org.       TXT   "v=spf1 mx -all"
_dmarc.s1ms.org. TXT  "v=DMARC1; p=quarantine; rua=mailto:dmarc@s1ms.org; ruf=mailto:dmarc@s1ms.org; adkim=s; aspf=s"
```

## Optional DKIM (requires signing support)

```
mail._domainkey.s1ms.org. TXT "v=DKIM1; k=rsa; p=YOUR_PUBLIC_KEY"
```

## Reverse DNS (PTR)

- Ask your hosting provider to set PTR for `YOUR_PUBLIC_IP` to `mail.s1ms.org`.

## App config to enable direct delivery

```
DOMAIN=s1ms.org
OUTBOUND_MODE=direct
OUTBOUND_HELO_DOMAIN=mail.s1ms.org
OUTBOUND_STARTTLS=true
```
