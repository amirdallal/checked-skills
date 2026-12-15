# Go-live run sheet: {{BUSINESS}}

A template for the owner. Fill every `{{...}}` from the launch profile and the DNS table, drop what does not apply,
and search the result for `{{` and for anything that looks like a key, token or password before handing it over.
The user decides how to share it.

**When:** {{DATE}}, {{START_TIME}}. **Who:** {{PEOPLE}}. Allow {{DURATION}}; most of it is waiting.

## What changes today

- Your website moves to {{MAIN_DOMAIN}}. {{OLD_DOMAINS_SENTENCE}}
- Your email does **not** change. Its records stay exactly as they are.
- Search engines will move over to the new site during the next few weeks.

## What you will do

1. Sign in at {{DNS_HOST}} on your own device. You may get a security code by email: you enter it yourself; nobody
   else needs it.
2. Open the DNS settings for **{{DOMAIN}}** and change only these rows:

   | Host | Type | Change from | Change to |
   |---|---|---|---|
   | {{ROWS}} |

3. Leave every MX row and every mail-provider record alone. Do not use any "connect" or "replace all" button.
4. Save, and say "saved". We check every nameserver from here, which can take from minutes to an hour.

## What we check before calling it live

Every nameserver shows the new records and the same mail records as before; the certificate is issued; every old
page address lands on the right new page; the sitemap is readable; a test enquiry reaches your inbox.

## If anything goes wrong

We put the old records back from this morning's snapshot (written down before anything changed). Email is never
affected, because its records never change.

## Afterwards (your steps)

{{OWNER_STEPS}}

Steps for {{DNS_HOST}} written from its help pages on {{DATE_CHECKED}}.
