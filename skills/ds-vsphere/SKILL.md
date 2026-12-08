---
name: ds-vsphere
description: Use when operating a VMware vCenter or ESXi host through the govc CLI - listing or inspecting VMs, hosts and datastores, powering a VM on or off, or creating, reverting and removing snapshots. Triggers include "vCenter", "vSphere", "ESXi", "govc", "snapshot this VM", "revert the VM".
license: MIT
compatibility: Requires govc and a POSIX shell. govc supports vSphere 7.0 and later.
---

# ds-vsphere

Drive a vCenter with govc through `scripts/vsphere-govc` (relative to this skill's directory). The wrapper reads every setting from the user's config, so nothing about a particular vCenter lives in this skill.

```sh
G="<this skill's directory>/scripts/vsphere-govc"
"$G" about
```

## Files

The config lives at `${XDG_CONFIG_HOME:-~/.config}/ds-vsphere/config`, or wherever `DS_VSPHERE_CONFIG` points (one config per vCenter). It holds no secrets, so read it freely.

```sh
GOVC_URL=https://vcenter.example.com/sdk
GOVC_INSECURE=1
VSPHERE_CRED_FILE=~/.config/ds-vsphere/credentials
VSPHERE_SCOPE=/DC/vm/Lab/Jane Doe
VSPHERE_TEMPLATE=/DC/vm/Templates/Linux
VSPHERE_TEMPLATE=/DC/vm/Templates/ubuntu-22.04
GOVC_RESOURCE_POOL=/DC/host/Cluster1/Resources
GOVC_DATASTORE=datastore1
```

- `GOVC_*` lines are exported to govc as-is, so any [govc environment variable](https://github.com/vmware/govmomi/blob/main/govc/USAGE.md) works (`GOVC_DATACENTER`, `GOVC_TLS_CA_CERTS`, ...).
- `VSPHERE_CRED_FILE` defaults to `credentials` next to the config.
- `VSPHERE_SCOPE` lines name the inventory folders the user owns. Repeat the key for several folders; leave it out when the user owns none.
- `VSPHERE_TEMPLATE` lines are what the user clones from, one per line: a template, or a folder whose templates (at any depth) all count. They and the placement lines are added the first time the user creates a VM.
- Values are taken literally: no quotes, no `$VAR` expansion.

The credential file holds `GOVC_USERNAME=` and `GOVC_PASSWORD=` lines. Only the user reads or writes it.

## First-time setup

Run this when the wrapper exits 3 (not configured) or the user asks to point the skill at another vCenter.

1. **govc.** If the wrapper exits 4, ask the user to install govc (`brew install govc`, or a binary from [govmomi releases](https://github.com/vmware/govmomi/releases)). Done when `govc version` prints a version.
2. **Connection.** Ask the user for:
   - the vCenter or ESXi address. Write it as `GOVC_URL=https://<host>/sdk`.
   - whether its certificate is self-signed. Yes → `GOVC_INSECURE=1`. A private CA → `GOVC_TLS_CA_CERTS=<path to CA file>`.
   - where their credential file is. Offer the default path. The password stays out of the chat: when the file does not exist yet, give the user this template to create themselves with mode 600, and wait until they confirm.
     ```sh
     GOVC_USERNAME=user@vsphere.local
     GOVC_PASSWORD=...
     ```
3. **Write the config** with those lines (directory mode 700, file mode 600). Run `"$G" about`. Done when it prints the product name and version. On a login or TLS error, show it to the user and return to step 2.
4. **Scope.** List the inventory with `"$G" ls /` and `"$G" find /<datacenter>/vm -type f`, show the folders, and ask which ones hold the user's own VMs. Add one `VSPHERE_SCOPE=` line per folder. Done when the user has picked folders or said they own none.
5. Tell the user the config path and what it now holds.

## Every session

1. Read the config to learn `VSPHERE_SCOPE`.
2. Discover the inventory with `ls` and `find` before acting. Datacenter, cluster and folder names come from the server, never from memory.

## Common commands

```sh
"$G" ls /                                            # datacenters
"$G" find "<scope folder>" -type m                   # VMs in a folder
"$G" find /<datacenter>/vm -type m | grep -i <name>  # search by name
"$G" vm.info "<VM path>"                             # power state, IP, guest, memory (-json for machine output)
"$G" snapshot.tree -vm "<VM path>" -D -i             # snapshots with ids and dates
"$G" vm.power -on "<VM path>"                        # -off (hard), -reset (hard reset), -s (guest shutdown), -r (guest reboot, not a reset)
"$G" vm.ip -v4 -wait 10m "<VM path>"                 # block until the guest reports an IPv4 address
```

Check `govc <command> -h` for flags rather than guessing (there is no `-reboot`; a guest reboot is `-r`).

To wait for a VM, use `vm.ip -wait` rather than `sleep` loops; it returns as soon as VMware Tools report an address. `vm.info` shows an empty IP for a while after a power-on or revert.

## Snapshot workflow

1. Inspect: `vm.info` for power state, `snapshot.tree -D -i` for existing snapshots.
2. Create: `"$G" snapshot.create -vm "<VM path>" -m -d "<description>" "<unique name>"`.
   - `-m` saves memory, so reverting a running VM leaves it running. It takes about a minute for a 16 GB VM.
   - Without `-m` it is faster, but reverting a powered-on VM leaves it powered off.
   - Put a timestamp in the name. Revert and remove select by name, and a duplicate name is ambiguous.
3. Revert: `"$G" snapshot.revert -vm "<VM path>" "<name>"`. Everything in the guest since the snapshot is lost.
   - Then read the power state with `vm.info` and power on only if it says `poweredOff`. A memory snapshot comes back already running, and `vm.power -on` then fails with "cannot be performed in the current state (Powered on)".
   - Wait for the guest with `vm.ip -v4 -wait`, not by reading `vm.info` once.
4. Remove: `"$G" snapshot.remove -vm "<VM path>" "<name>"`. Remove exactly the named snapshot; use `"*"` only when the user asks for all.
5. Verify with `snapshot.tree -D -i` and `vm.info` that only the intended snapshot changed.

## Create a VM from a template

A vCenter can hold hundreds of templates, so work from the user's list, never a full listing.

1. **Pick the template.** Candidates are the `VSPHERE_TEMPLATE` entries: a template path as-is, a folder expanded with `"$G" find "<folder>" -type m -config.template true`. When the config has none, or no candidate fits the task, ask the user which templates or template folders they use (a name or part of one). Resolve a template with `"$G" find / -type m -config.template true | grep -i "<name>"` and a folder with `"$G" find / -type f | grep -i "<name>"`, confirm the full path with the user, and add a `VSPHERE_TEMPLATE=` line for it.
2. **Placement.** When the config has no `GOVC_RESOURCE_POOL` or `GOVC_DATASTORE`, ask the user which cluster and datastore new VMs go to (`find / -type c`, `find / -type s` show the options) and add them to the config.
3. **Clone** into a scope folder, powered off unless the task needs it running:
   ```sh
   "$G" vm.clone -vm "<template path>" -folder "<scope folder>" -on=false "<new name>"
   ```
   `-link` makes a fast linked clone from the template's current snapshot; `-customization <spec>` applies a vCenter customization spec. Templates kept in a Content Library deploy with `library.deploy` instead.
   A full clone copies every disk and can take many minutes, so run it in the background. Its progress lines end in `\r`, so read the log through `tr '\r' '\n' | tail`.
4. Verify with `vm.info` and report the path, power state and IP. After a power-on, get the IP with `vm.ip -v4 -wait`. When none arrives, check that the NIC is connected (`device.info -vm "<VM path>" ethernet-*`) before suspecting the guest.

## Safety

- Read-only commands (`ls`, `find`, `*.info`, `snapshot.tree`) run freely.
- Before any write, print the full VM path you resolved and its power state.
- Writes act on VMs under a `VSPHERE_SCOPE` folder. A VM outside every scope folder needs the user to name it explicitly, because the account's permissions may reach other people's VMs.
- **Own VMs run without asking.** Inside scope, cloning a VM the task calls for, and powering on, off, resetting, rebooting, snapshotting or destroying a VM you created for that task, proceed without asking; report what you did.
- **Own snapshots run without asking.** Inside scope, when the user's task includes a snapshot cycle (for example "snapshot, run the test, revert"), create, revert to and remove the snapshots you made for that task, then report what you did.
- **Revert only when the task says to.** A finished step, a failed test or tidying up is never a reason to revert on your own; report the state and let the user decide.
- Ask the user before anything else destructive or disruptive, even inside scope: `vm.destroy` of a VM you did not create for this task, reverting to or removing a snapshot you did not make for this task, `vm.power -off/-reset/-r/-s` on a VM you did not create for this task, `vm.change`, `vm.migrate`, `datastore.rm`.

## Gotchas

- VM and folder names often contain spaces and `[ ]`. Quote every path, and prefer full inventory paths to bare names.
- `find -name/-iname` can fail with `ServerFaultCode: InvalidProperty` on some folders. Pipe `find -type m` to `grep -i` instead.
- `vm.info -vm.ip=<address>` finds a VM only when its VMware Tools report that address and the account can see the VM; empty output proves neither. Fall back to listing the scope folders' VMs with their `guest.ipAddress` from `vm.info -json`.
- `guest.*` commands (`guest.run`, `guest.ls`, ...) log in to the guest OS with `GOVC_GUEST_LOGIN=<user>:<password>`. Appliances often refuse that login ("Failed to authenticate with the guest operating system") even with working SSH credentials; use SSH when the guest offers it.
- `permissions.ls` may be denied to ordinary accounts, so effective privileges can be unknowable. Learn them by trying the operation on a VM inside scope.
