# Examples for chapters 11 and 12

| File | What it is | How it was checked |
|---|---|---|
| `mtu.py` | the tunnel arithmetic of Section 11.4 | run; its output is the table in the chapter |
| `overlay_mtu.py` | the overlay arithmetic of Section 12.4 | run; its output is the table in the chapter |
| `listener-host.yaml`, `listener-multus.yaml`, `listener-delivery.yaml` | values for the public `shard-listener` chart (`oci://ghcr.io/lightwebinc/charts/shard-listener`, chart 0.9.0) | `helm template` renders each; the output parses with `kubectl apply --dry-run=client --validate=false`. Not applied to a cluster |
| `consumer-service.yaml` | the Service a listener hands frames to | parses with `kubectl apply --dry-run=client --validate=false`. Not applied to a cluster |

```sh
python3 mtu.py
python3 overlay_mtu.py
helm template listener oci://ghcr.io/lightwebinc/charts/shard-listener --version 0.9.0 \
  -n bsv-mcast -f listener-host.yaml | kubectl apply --dry-run=client --validate=false -f -
```
