# Trade-Ai 1.3.0 RC2 validation
Date: 2026-12-24 IST. Linux Python 3.12.16.
Local: 113 tests passed; 22 installable archives (including five distinct versioned skills)
and both outer collections validated, extracted diagnostics/main and adapter startup tested.
The 77-row FYERS scenario uses synthetic values, not genuine FYERS returns.
User-provided host report: the separately named scanner pilot ran engine 1.3.0, passed startup and adapter checks.
The new five RC2 host installs are not yet verified. Actual unmodified FYERS data handoff and GitHub import
remain pending. No orders placed. Do not merge or publish until the agreed validation is complete.

## Executed commands
```text
python -m unittest discover -s tests -v
test_banknifty_monthly_only (test_all.Calendar.test_banknifty_monthly_only) ... ok
test_holiday_moves_expiry_back (test_all.Calendar.test_holiday_moves_expiry_back) ... ok
test_nifty_weekly_tuesday_and_monthly (test_all.Calendar.test_nifty_weekly_tuesday_and_monthly) ... ok
test_sensex_thursday (test_all.Calendar.test_sensex_thursday) ... ok
test_session_state (test_all.Calendar.test_session_state) ... ok
test_trading_day (test_all.Calendar.test_trading_day) ... ok
test_max_pain (test_all.Chain.test_max_pain) ... ok
test_misaligned_csv_is_rejected_not_guessed (test_all.Chain.test_misaligned_csv_is_rejected_not_guessed) ... ok
test_model_chain_and_ladder (test_all.Chain.test_model_chain_and_ladder) ... ok
test_parse_nse_csv (test_all.Chain.test_parse_nse_csv) ... ok
test_parse_nse_json_any_shape (test_all.Chain.test_parse_nse_json_any_shape) ... ok
test_payoff_bull_call_spread (test_all.Chain.test_payoff_bull_call_spread) ... ok
test_chain_labels_cover_every_source (test_all.DataIntegrity.test_chain_labels_cover_every_source) ... ok
test_instruments_have_as_of (test_all.DataIntegrity.test_instruments_have_as_of) ... ok
test_ladder_has_greeks (test_all.DataIntegrity.test_ladder_has_greeks) ... ok
test_rules_banner_flags_stale (test_all.DataIntegrity.test_rules_banner_flags_stale) ... ok
test_rules_banner_has_date_and_sources (test_all.DataIntegrity.test_rules_banner_has_date_and_sources) ... ok
test_banknifty_step (test_all.Moneyness.test_banknifty_step) ... ok
test_infer_step (test_all.Moneyness.test_infer_step) ... ok
test_labels_call (test_all.Moneyness.test_labels_call) ... ok
test_labels_put_reverse (test_all.Moneyness.test_labels_put_reverse) ... ok
test_impact (test_all.NewNewsFeatures.test_impact) ... ok
test_month_may_is_not_speculation (test_all.NewNewsFeatures.test_month_may_is_not_speculation) ... ok
test_verification_labels_never_say_verified (test_all.NewNewsFeatures.test_verification_labels_never_say_verified) ... ok
test_breakdown20_and_short_levels (test_all.NewScannerFeatures.test_breakdown20_and_short_levels) ... ok
test_long_levels_two_r (test_all.NewScannerFeatures.test_long_levels_two_r) ... ok
test_no_levels_without_direction (test_all.NewScannerFeatures.test_no_levels_without_direction) ... ok
test_orb_levels (test_all.NewScannerFeatures.test_orb_levels) ... ok
test_structure_bullish_bearish_sideways (test_all.NewScannerFeatures.test_structure_bullish_bearish_sideways) ... ok
test_parse_and_ist (test_all.News.test_parse_and_ist) ... ok
test_tags (test_all.News.test_tags) ... ok
test_block_holiday (test_all.Planner.test_block_holiday) ... ok
test_block_low_reward_risk (test_all.Planner.test_block_low_reward_risk) ... ok
test_block_one_lot_too_risky (test_all.Planner.test_block_one_lot_too_risky) ... ok
test_block_outside_entry_window (test_all.Planner.test_block_outside_entry_window) ... ok
test_block_sell_side (test_all.Planner.test_block_sell_side) ... ok
test_block_stop_above_entry (test_all.Planner.test_block_stop_above_entry) ... ok
test_charges_positive_and_sane (test_all.Planner.test_charges_positive_and_sane) ... ok
test_daily_loss_limit (test_all.Planner.test_daily_loss_limit) ... ok
test_expiry_day_warning (test_all.Planner.test_expiry_day_warning) ... ok
test_pass_and_sizing (test_all.Planner.test_pass_and_sizing) ... ok
test_stock_option_physical_settlement_warning (test_all.Planner.test_stock_option_physical_settlement_warning) ... ok
test_trade_limit (test_all.Planner.test_trade_limit) ... ok
test_unknown_lot_blocks (test_all.Planner.test_unknown_lot_blocks) ... ok
test_expired_is_intrinsic (test_all.Pricing.test_expired_is_intrinsic) ... ok
test_greeks_signs (test_all.Pricing.test_greeks_signs) ... ok
test_implied_vol_roundtrip (test_all.Pricing.test_implied_vol_roundtrip) ... ok
test_iv_none_below_intrinsic (test_all.Pricing.test_iv_none_below_intrinsic) ... ok
test_put_call_parity (test_all.Pricing.test_put_call_parity) ... ok
test_years_to_zero_after_expiry (test_all.Pricing.test_years_to_zero_after_expiry) ... ok
test_breakout20 (test_all.Scanner.test_breakout20) ... ok
test_orb_long_trigger_uses_close (test_all.Scanner.test_orb_long_trigger_uses_close) ... ok
test_orb_short_trigger_and_at (test_all.Scanner.test_orb_short_trigger_and_at) ... ok
test_orb_waiting (test_all.Scanner.test_orb_waiting) ... ok
test_oversold (test_all.Scanner.test_oversold) ... ok
test_range_still_forming (test_all.Scanner.test_range_still_forming) ... ok
test_rsi_extremes (test_all.Scanner.test_rsi_extremes) ... ok
test_too_little_data (test_all.Scanner.test_too_little_data) ... ok
test_grid_monotonic_and_zero_move_now_is_entry (test_all.Scenarios.test_grid_monotonic_and_zero_move_now_is_entry) ... ok
test_deterministic_and_probabilities_sum (test_all.Simulator.test_deterministic_and_probabilities_sum) ... ok
test_nearer_target_hit_more_often (test_all.Simulator.test_nearer_target_hit_more_often) ... ok
test_returns_by_slot_and_replay (test_all.Simulator.test_returns_by_slot_and_replay) ... ok
test_slots_round_up_to_grid (test_all.Simulator.test_slots_round_up_to_grid) ... ok
test_zero_movement_decays (test_all.Simulator.test_zero_movement_decays) ... ok
test_all_help_and_diagnostics (test_bundles.IsolatedSkills.test_all_help_and_diagnostics) ... ok
test_bundle_bytes_match_canonical (test_bundles.IsolatedSkills.test_bundle_bytes_match_canonical) ... ok
test_news_network_failure (test_bundles.IsolatedSkills.test_news_network_failure) ... ok
test_news_saved_rss (test_bundles.IsolatedSkills.test_news_saved_rss) ... ok
test_offline_requires_spot (test_bundles.IsolatedSkills.test_offline_requires_spot) ... ok
test_options_offline (test_bundles.IsolatedSkills.test_options_offline) ... ok
test_planner_status (test_bundles.IsolatedSkills.test_planner_status) ... ok
test_scanner_csv (test_bundles.IsolatedSkills.test_scanner_csv) ... ok
test_scanner_network_failure (test_bundles.IsolatedSkills.test_scanner_network_failure) ... ok
test_scanner_universe (test_bundles.IsolatedSkills.test_scanner_universe) ... ok
test_simulation_offline (test_bundles.IsolatedSkills.test_simulation_offline) ... ok
test_time_machine_csv (test_bundles.IsolatedSkills.test_time_machine_csv) ... ok
test_install_commands_in_readme (test_plugin.Manifests.test_install_commands_in_readme) ... ok
test_manifest_only_contains_plugin_json_and_marketplace (test_plugin.Manifests.test_manifest_only_contains_plugin_json_and_marketplace) ... ok
test_marketplace_json (test_plugin.Manifests.test_marketplace_json) ... ok
test_plugin_json (test_plugin.Manifests.test_plugin_json) ... ok
test_ascii_only_source (test_plugin.Portability.test_ascii_only_source) ... ok
test_no_posix_only_apis (test_plugin.Portability.test_no_posix_only_apis) ... ok
test_no_shell_invocation_and_no_third_party_imports (test_plugin.Portability.test_no_shell_invocation_and_no_third_party_imports) ... ok
test_no_zoneinfo_dependency (test_plugin.Portability.test_no_zoneinfo_dependency) ... ok
test_paths_use_os_path_join_not_hardcoded_separators (test_plugin.Portability.test_paths_use_os_path_join_not_hardcoded_separators) ... ok
test_text_open_has_encoding (test_plugin.Portability.test_text_open_has_encoding) ... ok
test_documented_flags_exist_in_scripts (test_plugin.Skills.test_documented_flags_exist_in_scripts) ... ok
test_each_skill_is_a_valid_skill (test_plugin.Skills.test_each_skill_is_a_valid_skill) ... ok
test_every_skill_carries_the_safety_text (test_plugin.Skills.test_every_skill_carries_the_safety_text) ... ok
test_exactly_the_five_skills (test_plugin.Skills.test_exactly_the_five_skills) ... ok
test_no_claude_specific_path_variable (test_plugin.Skills.test_no_claude_specific_path_variable) ... ok
test_no_duplicate_skill_names (test_plugin.Skills.test_no_duplicate_skill_names) ... ok
test_referenced_scripts_exist (test_plugin.Skills.test_referenced_scripts_exist) ... ok
test_end_to_end_actual_replay (test_v130.Regression.test_end_to_end_actual_replay) ... ok
test_explicit_ist_and_naive_rejected (test_v130.Regression.test_explicit_ist_and_naive_rejected) ... ok
test_fallback_network_mock (test_v130.Regression.test_fallback_network_mock) ... ok
test_future_chain_rejected (test_v130.Regression.test_future_chain_rejected) ... ok
test_fyers_adapter_drops_incomplete (test_v130.Regression.test_fyers_adapter_drops_incomplete) ... ok
test_fyers_offsession_not_silently_deleted (test_v130.Regression.test_fyers_offsession_not_silently_deleted) ... ok
test_fyers_reported_77_row_shape (test_v130.Regression.test_fyers_reported_77_row_shape) ... ok
test_fyers_symbol_mismatch (test_v130.Regression.test_fyers_symbol_mismatch) ... ok
test_historical_model_clock (test_v130.Regression.test_historical_model_clock) ... ok
test_incomplete_json_rejected (test_v130.Regression.test_incomplete_json_rejected) ... ok
test_missing_opening_candle (test_v130.Regression.test_missing_opening_candle) ... ok
test_missing_values_rejected (test_v130.Regression.test_missing_values_rejected) ... ok
test_model_small_sample_warning (test_v130.Regression.test_model_small_sample_warning) ... ok
test_news_cutoff (test_v130.Regression.test_news_cutoff) ... ok
test_no_incomplete_trigger (test_v130.Regression.test_no_incomplete_trigger) ... ok
test_partial_oi (test_v130.Regression.test_partial_oi) ... ok
test_replay_no_missing_fill_guess (test_v130.Regression.test_replay_no_missing_fill_guess) ... ok
test_replay_stop_first_and_gap (test_v130.Regression.test_replay_stop_first_and_gap) ... ok
test_replay_time_exit_slippage (test_v130.Regression.test_replay_time_exit_slippage) ... ok
test_risk_block_replay_zero (test_v130.Regression.test_risk_block_replay_zero) ... ok

----------------------------------------------------------------------
Ran 113 tests in 2.897s

OK

python tools/validate_archives.py dist
PASS india-scanner.zip : 1 skill(s), integrity and extracted CLI execution
PASS india-news.zip : 1 skill(s), integrity and extracted CLI execution
PASS india-options.zip : 1 skill(s), integrity and extracted CLI execution
PASS india-plan.zip : 1 skill(s), integrity and extracted CLI execution
PASS india-timemachine.zip : 1 skill(s), integrity and extracted CLI execution
PASS india-scanner-v130.zip : 1 skill(s), integrity and extracted CLI execution
PASS india-news-v130.zip : 1 skill(s), integrity and extracted CLI execution
PASS india-options-v130.zip : 1 skill(s), integrity and extracted CLI execution
PASS india-plan-v130.zip : 1 skill(s), integrity and extracted CLI execution
PASS india-timemachine-v130.zip : 1 skill(s), integrity and extracted CLI execution
PASS openai-india-trader-ai-v1.3.0.zip : 5 skill(s), integrity and extracted CLI execution
PASS openai-india-scanner-v1.3.0.zip : 1 skill(s), integrity and extracted CLI execution
PASS openai-india-news-v1.3.0.zip : 1 skill(s), integrity and extracted CLI execution
PASS openai-india-options-v1.3.0.zip : 1 skill(s), integrity and extracted CLI execution
PASS openai-india-plan-v1.3.0.zip : 1 skill(s), integrity and extracted CLI execution
PASS openai-india-timemachine-v1.3.0.zip : 1 skill(s), integrity and extracted CLI execution
PASS claude-india-trader-ai-v1.3.0.zip : 5 skill(s), integrity and extracted CLI execution
PASS claude-india-scanner-v1.3.0.zip : 1 skill(s), integrity and extracted CLI execution
PASS claude-india-news-v1.3.0.zip : 1 skill(s), integrity and extracted CLI execution
PASS claude-india-options-v1.3.0.zip : 1 skill(s), integrity and extracted CLI execution
PASS claude-india-plan-v1.3.0.zip : 1 skill(s), integrity and extracted CLI execution
PASS claude-india-timemachine-v1.3.0.zip : 1 skill(s), integrity and extracted CLI execution
PASS collection archive and both marketplace source catalogs

```
