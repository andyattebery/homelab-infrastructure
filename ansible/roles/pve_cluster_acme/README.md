# pve_cluster_acme

Gives a Proxmox cluster what its nodes need for Let's Encrypt certificates: an ACME account, and the DNS plugin that answers Let's
Encrypt's check through Cloudflare. `pve_node_acme` then orders each node's certificate, and Proxmox renews it by itself.

## Status: Production

## Inputs

All required, from `group_vars/all`. The role has no defaults.

- **`cloudflare_api_token`**: a token that may edit the domain's DNS records. Proxmox doesn't check it. With a wrong one, the next
  order or renewal fails.
- **`cloudflare_account_id`**: the Cloudflare account the domain is in. With a wrong one the plugin doesn't find the domain, and
  the same happens.
- **`pve_acme_contact_email`**: the address of the Let's Encrypt account. Read only while the cluster has no account called
  `default`.

## Example

From `playbook-prod-proxmox-cluster.yaml`, on one node, after it has joined the cluster:

```yaml
    - name: Configure cluster-wide PVE state
      when: inventory_hostname == pve_cluster_designated_runner
      block:
        - name: Configure cluster-level ACME
          ansible.builtin.import_role:
            name: pve_cluster_acme
```

## A changed token

Every run compares what the plugin holds with `cloudflare_account_id` and `cloudflare_api_token`, and writes them when they differ.
The plugin is the cluster's, so a run on one node is enough for all of them.

## Traps

- **The plugin is called `cloudflare`,** because `pve_node_acme` asks for it by that name. A Cloudflare plugin with another name is
  left alone.
- **The plugin's text is replaced as a whole.** A line added to it in the web UI is gone after the next run.
- **Two commands print the token in the clear:** `pvesh get /cluster/acme/plugins` and `pvenode acme plugin list`.
- **The token goes in on stdin.** A command line shows in `ps`, and Ansible logs it to the host's journal. `no_log` keeps stdin out
  of that log. It hides failures too, so a failed run prints the program's own message in "Say what failed, without the secrets".
- **What a renewal said:** on that node, `pvenode task list --typefilter acmerenew` lists the tasks, and `pvenode task log <UPID>`
  prints one.

## Tests

Five cases against stand-ins for `pvesh` and `pvenode`. The command is at the top of `tests/test.yml`.

What they can't show is that the real `pvenode` stores the text as it was given. On a cluster, a second run that changes nothing does.
