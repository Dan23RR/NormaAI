# What these reports are

- `golden_v2_api_*`: real runs on the API with a language model, October and November 2026.
  [docs/MODELS.md](../../../docs/MODELS.md) says what each one measures, and why "Precision" and
  "Suite Pass: NO" do not mean what they seem to.
- `golden_set_2026-02-27*`: **not measures.** They are trials of the test program, in February 2026:
  the answers were made from the expected ones, no system answered (every case took less than a
  millisecond), and all seven give the same precision, 0.98. Three of them say "DEMO"; the other four
  do not say it.
- `monte_carlo_*`: **not measures.** They are simulations on invented companies and amounts.
