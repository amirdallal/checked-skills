# Registration record

Each eval protocol was committed before its held-out prompts, and both before any run under it. This file records
what was registered: the commit times, and the SHA-256 of each protocol and prompt file as it was committed then.

This repository's public history starts from one commit, made when it was published, so `git log` here cannot show
the order. The order was kept on the maintainer's private history, where it was checked; the commit times below come
from there. **That history is not public. The ordering, and the fact that these hashes were taken at registration,
rest on the maintainer's statement.** What you can check here: the files match the hashes below, byte for byte, and
from the first public commit on, any change to a registered file or to this record shows in `git log`.

`python tools/validate.py` checks every hash on every pull request: a registered file that changes by one byte fails
the pack unless this record changes with it, and that change is in the diff. It also fails if a prompt file in a
registered folder, or a protocol, is missing from this record; the tests fail if this record is deleted. To check by
hand on Linux (on macOS use `shasum -a 256 -c` instead of `sha256sum -c`):

```sh
grep -E '^[0-9a-f]{64}  evals/' evals/REGISTRATION.md | sha256sum -c
```

The protocols name a few of the maintainer's own work items by their internal labels. They stay as registered:
changing one byte would break the check.

## Protocol v1: `evals/PROTOCOL.md`, headline set held-out v2

| Step | Commit time (UTC) |
|---|---|
| The protocol, alone in its commit | 2026-12-15 02:35 |
| The 23 held-out v2 prompt files | 2026-12-15 02:46 |
| The runner, the workspace and the call limit | 2026-12-15 02:49 |
| The saved runs and the results | 2026-12-15 03:30 |

Check this protocol alone:
`grep -E '^[0-9a-f]{64}  evals/(PROTOCOL\.md|heldout-v2/)' evals/REGISTRATION.md | sha256sum -c`

```text
c4420da0640151c8a46d6dfeccb84fad2134dc9a8a66aab33ca25a493727e895  evals/PROTOCOL.md
027e8425137dc8f5fb3b95beb6a449e2e3ca22d54494f060114ac42c3cb6ac24  evals/heldout-v2/client-proposal.json
352e58a879e06134b1d94e7738d489640823087c37d7536fb6772d5a4e706b50  evals/heldout-v2/job-application-tailor.json
b2506e5231bca561df94c62525060c440e9cfa185e7bb081f09b59e6effa5b53  evals/heldout-v2/lead-scout.json
54dfd9a4528fdbddf6c61803f2b00d863a6f4e39d9b2898ace461434047a49d3  evals/heldout-v2/migration-safety-review.json
1b02880842a49cd5f21fdcf5b96697d7eb327fd0527fef2e3e624f22483d0d0a  evals/heldout-v2/multi-tenant-guardian.json
2e74c27688369410e18371cf849b338bbd32dabe637666d3b83ee3fa2dfa9dbf  evals/heldout-v2/rtl-docx.json
738d5c8cb365c1554694f26756e9458bedcd32e0c9f02bc39b5505bd1f94a60e  evals/heldout-v2/self-hosted-runners.json
158291a9568ea4b49952bb3ec5162e38860f3f141e93d5f4ee3b49e054c8b981  evals/heldout-v2/sign-off-check.json
4d2ef619e5193baa9354b9dfee77fa748457974e68688a8247b91771666b8d10  evals/heldout-v2/site-harvest.json
717d0b798a6bf55117b2251929e7f50ed563a7c89682e163973d00f0cbaac214  evals/heldout-v2/site-launch.json
8327a28f84d72253f2b57eca749993934b1132df72cfb799464c8aecb291dae2  evals/heldout-v2/skill-scout.json
889d16cb466608fe01d829f7c8a147f2980078bae0962d7575dee002d7fdc943  evals/heldout-v2/teardown.json
6a8bc0a075ec87c3e1aa6397cfc74ba12cae9a4fddb242a46f154bcf8fe7e4ec  evals/heldout-v2/webaudit-admin.json
85501345697f09a20496da56c915426ad8d5eff58d421d4c03f2ed32028b3301  evals/heldout-v2/webaudit-code-quality.json
f42e364c8cd0f3fad90a5bc94a5991fa69ef96bada2643d896a6464e498ce90b  evals/heldout-v2/webaudit-ecommerce.json
0712b3e4910b4740913f843d9bfd319222378057e3ff95ff5c9ccc6768709aad  evals/heldout-v2/webaudit-marketing.json
a156b1162b1a8d99ec48202ac5aef26734c842bf9313d21c80b8813884e1934a  evals/heldout-v2/webaudit-performance.json
9089ce411487a58e719bb1b88e1faf8564fb5d0159a4875d4519df18cc4db793  evals/heldout-v2/webaudit-security.json
21546be859cbfbcc24bb0587109cd091dc3d8b2f6112b78053379f0906567c8a  evals/heldout-v2/webaudit-seo.json
ed389c7767267637710bec33c81fe5f692583b2a50f4e0ccb6ac6663ad081258  evals/heldout-v2/webaudit-stress.json
b0babe278129eaf959a3fca16f30e43cfb35f13f98be08df2df980f0c8df8662  evals/heldout-v2/webaudit-ux-a11y.json
7698ec75876323b09eaa8cdd7d9e48915710fc67751f0f0deb4cd42288cdb50f  evals/heldout-v2/webaudit.json
3df1de94e15922b17e60e2a997d10fe3702047c4a5a2bfde1765f5d7c72a2318  evals/heldout-v2/worktree-windows-rescue.json
```

`evals/heldout-v2/README.md` was written after the measurement, so it is not registered.

## Protocol v2: `evals/PROTOCOL-v2.md`, headline set held-out v3 (in force)

The protocol's first line says it was "committed and pushed on its own". Its commit held the protocol and the tool
and test changes that read it (the protocol in force, its cost cap and locks): no prompt and no run. The line stays
as registered.

| Step | Commit time (UTC) |
|---|---|
| The protocol, with the tool changes that read it (no prompts, no runs) | 2026-12-15 20:37 |
| The 23 held-out v3 prompt files and their README | 2026-12-15 20:44 |
| The one tuning round, on the spent sets only | 2026-12-15 21:25 |
| The saved runs and the results | 2026-12-15 22:19 |

Check this protocol alone:
`grep -E '^[0-9a-f]{64}  evals/(PROTOCOL-v2\.md|heldout-v3/)' evals/REGISTRATION.md | sha256sum -c`

```text
0adb4c347b06a2a07ac025c7ee950bb71c2987be6f18d004398712987ecb18ab  evals/PROTOCOL-v2.md
127bc1e70b368ecf52257ae3c9509ec7dfdd16ee5ab923e76ea58f8e4b4d8174  evals/heldout-v3/README.md
390c4c927ae446a1372da8a480c81116b26440dec498334325e8b6f00b2e5b56  evals/heldout-v3/client-proposal.json
61d47c22f198146716808154b0e3eaada2a852920de781d6a41f6606798a9d9f  evals/heldout-v3/job-application-tailor.json
db68ca8b1da13beeaa0382782409242d4cea91481f50fa89e8a27da9ca3c1f63  evals/heldout-v3/lead-scout.json
c691def9eb2d7411ceaaf3db1d20959e54553700db4e688ffa85cafd84900d34  evals/heldout-v3/migration-safety-review.json
edf393c022bb5d4be239e7166932be593c3ca32f7bd7efc46c126e758fcdeec8  evals/heldout-v3/multi-tenant-guardian.json
68298338c0e59ef9cba4ed4ddc37b8b4dc339a9640d6b3f76065b934705efe08  evals/heldout-v3/rtl-docx.json
d8746a993d22f996dc8e706d72014ce1ce7ab4cbfea7f4ecedff937b77af3ba9  evals/heldout-v3/self-hosted-runners.json
ee93121b7e028f4dd78e4770f60a7c9d1a7e4aa569dd5f08b4373165285f7ebf  evals/heldout-v3/sign-off-check.json
8223319da9cf983e93d6df46030fc44703eaff9292abd34bf7e1021da86abcb6  evals/heldout-v3/site-harvest.json
a152972da44a0df5ea99ef78228ef13419914e170a421dd2caeac39e8798170f  evals/heldout-v3/site-launch.json
d1131b3e2df23f23842bec72e0269e6cb6a8099e4f0eb68da97e2588d6eedd3e  evals/heldout-v3/skill-scout.json
5e225bf1d40622afd677dbe7e3d14a72ecbc43c5714d77c4a4af7100176dbe2e  evals/heldout-v3/teardown.json
ea051e3fc7c1ff7463e533b1e76e4416e78225d2d5b28f0c91b16249d0ecff26  evals/heldout-v3/webaudit-admin.json
6943ce71a5da5f5cf05f4b95ca47ebc8f3e1cf4b2c0a0db1c186c8bba209d008  evals/heldout-v3/webaudit-code-quality.json
29649f075e9d33cbd9d93277a7215460a101a1e3bc1c9dd186d107b49d579737  evals/heldout-v3/webaudit-ecommerce.json
0e3a85af453b7f879c5e22bb9a6bea35b401070811b7799568de20947a4578c6  evals/heldout-v3/webaudit-marketing.json
1f336bf3e7eca6b0dfdb2dfb3b92905ac45a28e0cc9361650b791a9a69be8e39  evals/heldout-v3/webaudit-performance.json
f32382b5340a6d97abd6e0db36c265445dfa7cc5794186f3ccd73edca37ca7b3  evals/heldout-v3/webaudit-security.json
cc1fa28bc92487c4bec8dd1ccbf0199749f5f25aa8774c40b620416560657493  evals/heldout-v3/webaudit-seo.json
c0aa7c1db602ca32e7622e428ecc9c718f9ba622d86d9c371d92a817f5e844b1  evals/heldout-v3/webaudit-stress.json
0f990ede01363535884fc09abc5d3287982724f80260d3c72c7f1c72c94c0e0a  evals/heldout-v3/webaudit-ux-a11y.json
68dc565da8286bc62c4734d2ac00c5d592c1864d9388a2c0c11234a50f83832a  evals/heldout-v3/webaudit.json
4dfbc9f81f86edfaec1544e1a60d8b5cc1cd2bc06a4db21b091f75fb84370e8b  evals/heldout-v3/worktree-windows-rescue.json
```

## The next protocol

A protocol v3 registers here too, in the pull request that commits it: its own section, the SHA-256 of the protocol
and of each prompt file, and the commit times once the measurement lands. `tools/validate.py` fails if an
`evals/PROTOCOL*.md` file, or a prompt file of a set a protocol registered (`REGISTERED_BY` in
`tools/skillpack/checks_evals.py`), is not listed here.
Held-out v1 (`evals/heldout/`) predates both protocols and is not registered. From the first public commit on, a pull request that registers a
protocol or records a measurement is merged with a merge commit, not a squash, so that order is on `main` itself and
anyone can check it with `git log`.
