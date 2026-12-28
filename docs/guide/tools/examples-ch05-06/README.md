# Examples for chapters 5 and 6

Builds every worked example of chapters 5 and 6 with the reference
encoders and decodes each one back.

```sh
GOWORK=off go run .
```

The signed message (example 6.9) changes on every run: its signature
carries a key ID chosen at random.
