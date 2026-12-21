# Privacy

checked-skills is a set of instructions and a few scripts that your own AI assistant reads and runs on your machine.
It has no server, no account and no telemetry, and it sends nothing to its author.

It does not follow that nothing leaves your machine. This is what can.

## Your assistant's model provider

What your assistant reads while it uses a skill (your files, a CV, client details, code, fetched pages) is handled by
whoever provides the model, under your agreement with them.

## Websites and services

A skill works with the sites and services your request involves. Depending on the skill, that means:

| Skill | What it contacts |
|---|---|
| webaudit and its members | The site you name. Some also use web search, competitor pages, Google's PageSpeed tools (which receive the page address), public TLS checkers (asked first), and your package manager's vulnerability service (which receives your dependency list). The stress audit can send load to a test copy of the site, only on your go. |
| lead-scout | Web search, directories and the business sites it finds. Its history check sends a business's domain name to rdap.org (and on to the registry it redirects to) and to the Internet Archive. |
| site-harvest | The site you name, the hosts it redirects to, and every host that serves an image listed for download. |
| site-launch | The hosts you name and hosts they redirect to, DNS servers, and your hosting provider's tools. Its sitemap check identifies itself as Googlebot. |
| teardown, client-proposal | Web search and public pages about the company or products in your request. |
| job-application-tailor | The job post link you give, and possibly the company's own pages. |
| self-hosted-runners | GitHub (through your own `gh` sign-in, and the runner it registers, which stays connected) and package and image registries. |
| sign-off-check, multi-tenant-guardian, worktree-windows-rescue | Only what the work points to, such as a pull request, a CI run or a cited source. |

Sites see an ordinary request from your machine or your assistant's tools, including your network address. A browser
also loads whatever a page embeds. Tools a skill asks your assistant to use (a browser, web search, `npx`, `gh`, your
hosting CLI) are other people's software with their own terms.

migration-safety-review and rtl-docx need no network.

## Files on your machine

Skills read what you point them at and write their results to your own folders. Two things are worth knowing:

- **skill-scout** reads your local Claude Code session transcripts, installed skills and, if you name one, a
  repository's history. It writes its working files under `~/.cache/skill-scout/`, and they stay until you delete
  them. Your assistant reads its summary, which redacts prompts and titles but still shows project, command and file
  names, and your git email address when you name a repository.
- **lead-scout** saves business contact details it finds in a `lead-scout/` folder. It drops personal mailboxes and
  direct lines.

## The rest of this repository

A plugin holds only its skills. The repository's own tools, including the eval runner that calls a model, are for
maintaining the pack; no skill runs them.

## Questions

Open an issue on [GitHub](https://github.com/amirdallal/checked-skills/issues). Do not put personal data in it. To
report a security problem privately, see [SECURITY.md](SECURITY.md).
