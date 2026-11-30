{ lib, pkgs, user, inputs, ... }:

# Linux-only home config, layered on top of home.nix.
# Covers the Homebrew CLI tools from configuration.nix that make sense on a headless server.
{
  imports = [ inputs.rex.homeManagerModules.default ];

  # Installs the rex command, its xterm-rex terminfo entry, and its ssh guard in ~/.ssh/config.
  # Each host's hosts/<host>/home.nix runs the rex server.
  programs.rex.enable = true;
  # home-manager owns ~/.ssh/config so programs.rex can add its ssh guard.
  programs.ssh = {
    enable = true;
    enableDefaultConfig = false;
  };

  # Claude on NixOS hosts reads the shared rules plus the NixOS-only ones. The imports
  # resolve to the live checkout, so edits to either file apply without a rebuild.
  home.file.".claude/CLAUDE.md".source = lib.mkForce (pkgs.writeText "CLAUDE.md" ''
    @~/.dotfiles/home/AGENTS.md
    @~/.dotfiles/home/AGENTS-nixos.md
  '');

  home.homeDirectory = "/home/${user}";
  home.stateVersion = "26.05";
  home.packages = with pkgs; [
    tmux
    gh          # GitHub CLI
    uv          # Python; the activation below installs the default interpreter with it
    nodejs_26   # stands in for nvm; global npm installs go to ~/.npm-global
    opentofu    # open-source Terraform fork; command is `tofu`
    gdal        # ogr2ogr
    tippecanoe
    claude-code # from nixos-unstable via the overlay in flake.nix
    chromium    # headless browser for chrome-devtools-axi; Google Chrome has no aarch64 Linux build
  ];
  home.sessionVariables = {
    # The Nix store is read-only, so `npm install -g` needs a user prefix.
    NPM_CONFIG_PREFIX = "$HOME/.npm-global";
    # chrome-devtools-axi looks for Google Chrome by default; point it at Nix's Chromium.
    CHROME_DEVTOOLS_AXI_EXECUTABLE_PATH = "${pkgs.chromium}/bin/chromium";
  };

  # Global python/python3 shims in ~/.local/bin. Idempotent, so a no-op once installed.
  # The downloaded Pythons are generic Linux binaries; programs.nix-ld on the host runs them.
  home.activation.uvPython = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    run ${pkgs.uv}/bin/uv python install --default 3.15
  '';

  # The T3 Code server. nixpkgs has no package, and T3 updates itself (`t3 update`) and owns
  # its systemd user unit, so nix only installs the npm launcher once. Then run
  # `t3 service install` and `t3 up --lan --no-connect` on the host, and link it from the Mac
  # with `t3 environment link http://<host>.<tailnet>.ts.net:3773`.
  # T3 also writes settings.json, so nix sets only the keys in the jq filter: the Mac may link this
  # host, and threads stopped by a usage limit resume when it resets.
  home.activation.t3 = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    if [ ! -x "$HOME/.npm-global/bin/t3" ]; then
      run env PATH="${pkgs.nodejs_26}/bin:$PATH" NPM_CONFIG_PREFIX="$HOME/.npm-global" \
        npm install -g t3
    fi
    run ${pkgs.bash}/bin/bash -c '
      f="$HOME/.t3/userdata/settings.json"
      mkdir -p "$(dirname "$f")"
      [ -f "$f" ] || echo "{}" > "$f"
      ${pkgs.jq}/bin/jq ".linkedEnvironmentsEnabled = true | .autoResumeLimitedThreads = true" "$f" > "$f.new" && mv "$f.new" "$f"
    '
  '';

  programs.zsh = {
    initContent = ''
      # uv's python/python3 shims and `uv tool install` binaries, then global npm installs.
      export PATH="$HOME/.local/bin:$HOME/.npm-global/bin:$PATH"
    '';
    shellAliases.ll = "ls -alh --color=auto";  # GNU ls: -G would hide the group column
  };
}
