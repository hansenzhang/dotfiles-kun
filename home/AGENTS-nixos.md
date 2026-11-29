# NixOS hosts (`desktop`, `oci`)

- There is no `/bin/bash`. Scripts use `#!/usr/bin/env bash`.
- Playwright's bundled Chromium lacks system libraries. Use the system one: `env -u LD_LIBRARY_PATH CHROMIUM=$(which chromium)`.
- Missing tools come from nix: `nix shell nixpkgs#<pkg> -c <cmd>` (for example `dig`, `whois`, `sqlite`).
