# What these reports are

- `golden_v2_api_*`: three real runs on the API with a language model, 3 and 9 November 2026.
  [docs/MODELS.md](../../../docs/MODELS.md) says what they measure, and why "Precision" and "Suite
  Pass: NO" do not mean what they seem to. The other thirteen runs behind that page, from October to
  24 November 2026, are not in the repository.
- `golden_set_2026-02-27*`: **not measures.** They are trials of the test program, in February 2026:
  the answers were made from the expected ones, no system answered (every case took less than a
  millisecond), and all seven give the same precision, 0.98. Three of them say "DEMO"; the other four
  do not say it.
- `monte_carlo_*`: **not measures.** They are simulations on invented companies and amounts.
