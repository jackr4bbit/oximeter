# Oximeter
## A free uptime page that you don't have to self-host.

---

![PyPI Version](https://img.shields.io/pypi/v/oximeter?style=for-the-badge)

## Why

While not all status pages are paid, open-source ones typically require self-hosting, which is problematic if you only have one server or if all your domains go through one reverse proxy. With Oximeter, [you don't have to host it yourself](#dns) if you don't want to!

## Usage

You can self-host Oximeter or you can use my server!

### DNS

On a subdomain, create a CNAME record pointing to `oximeter.jackhuey.com`.

Put your config file at `https://<PARENT DOMAIN>/oximeter.yaml`:
- for `uptime.example.com`, put a config file at `https://example.com/oximeter.yaml`
- for `uptime.abc.example.com`, put a config file at `https://abc.example.com/oximeter.yaml`

If you set up Oximeter on a normal domain (not a subdomain), you may create a TXT record containing `oximeter-config=<CONFIG_DOMAIN>` (e.g. if your Oximeter domain is `mystatuspage.com` and your config file is at `https://mysite.com/oximeter`, create the TXT record `oximeter-config=mysite.com` for `mystatuspage.com`)

### Installation (self-hosting)

```bash
pip install oximeter
```

#### Command

`oximeter <PATH_TO_CONFIG_FILE> [-p --port <PORT>] [--host <HOST>] [--max-new-ssl-per-hour <MAX_SSL>]`

Default port is `8080` and default host is `0.0.0.0`.

If no config file is passed, Oximeter will automatically get the config file from the parent domain of where it is set up (see [DNS](#dns)).

If you are running Oximeter without a config file, you may want to set it up behind a reverse proxy such as Caddy that automatically downloads SSL certificates (as Oximeter does not natively support HTTPS). However, due to the fact that it's dynamic which domains it works for, bad actors may try to get your IP banned from Let's Encrypt by spamming. Therefore, you can point your reverse proxy server to `<OXIMETER_HOST>:<OXIMETER_PORT>/checkCNAME` (e.g. with Caddy's `ask` in the `auto_https` block) which will check if the requested domain CNAMEs to the server's IP and will rate limit. You can set the max amount of new SSL certificates per hour with `--max-new-ssl-per-hour` (default is 15).
> [!NOTE]
> `/checkCNAME` may fail if your reverse proxy server (what people are CNAMEing to) has a different (public) IP address than the Oximeter server.

## Config

Oximeter config files are written in YAML. They have keys:
- `name`, `str`, the display name for your uptime page
- `logo`, `str`, the URL for the logo to display for your uptime page (optional)
- `services`, `list` of keys
  - `url`, `str`, the URL for the service
   > [!NOTE]
   > If the URL begins with `http://` or `https://`, Oximeter will make a HTTP request to check if they're up. If the URL doesn't but it does contain a port, Oximeter will try to open an empty socket to the server. If the URL doesn't contain a port either, Oximeter will ping the server (ICMP).
  - `name`, `str`, the display name for the service

```yaml
name: Jack Huey's Projects
logo: https://jackhuey.com/logo.png

services:
  - url: https://jackhuey.com/
    name: Main site
  - url: https://blog.jackhuey.com/
    name: Blog
```