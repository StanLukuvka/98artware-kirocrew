# Test prune (Tests 3 of 3)

The owner asked for "removing a lot of the pointless ones". Every removal is listed below with the rule it
falls under and what still fails if the behaviour breaks.

Rules (one letter each):

- **D** Duplicate: another test fails for the same bug (same code path, same assertion shape).
- **W** Pins wording or layout nobody depends on (copy, CSS values outside the acceptance criteria, source greps).
- **L** Tests the library, the framework or the fake rather than this app.
- **P** Over-parametrised: cases that hit the same branch as a case that stays.
- **H** Tests an internal helper already covered through the public path.

Kept on purpose, even where they look redundant: gates (`allow_render`, `render_approval`, `allow_win32`,
`allow_requests`), auth and owner checks, path and git hardening, secret redaction, the Crew contract (manifest, MCP
wire, routes), data-loss paths (save, revert, use this take, migration), the demo-desk removal (Requirement 5.13), the
colour and font tests (Requirement 13.1, 13.2), `.lad/` and licence (16.4), the README tests that Requirements
1, 8, 21 and 22 name, the fake desk's busy, failure, slow and enter/exit counting tests (16.2), and every test that
exists because of a walkthrough bug.

Counts (test ids, parametrised cases counted one by one): 1358 before, 1096 after, 262 removed.
D 53, W 37, L 13, H 3, P 156.

## Whole tests removed

| File::test | Rule | What still covers it |
| --- | --- | --- |
| backend/test_ui_static::the_page_containers_have_no_teal_fill_and_the_window_width_is_capped | W | Nothing, on purpose. The teal desktop and colours stay pinned by `the_css_has_the_title_bar_desktop_and_bevel_tokens` (13.1). |
| backend/test_ui_static::the_settings_form_is_capped_and_every_field_kind_has_a_width | W | Nothing; exact CSS widths. |
| backend/test_ui_static::the_menu_bar_and_the_fake_window_buttons_are_gone_from_css_and_code | W | Nothing; a removed look. `every_css_class_starts_with_a98` still fails on a stray class. |
| backend/test_ui_static::the_four_status_dot_colours_are_drawn | W | Nothing; class names. `every_css_class_starts_with_a98` checks the stylesheet's classes. |
| backend/test_ui_static::every_owner_action_label_appears_in_the_page_files | D | `ui/test/page.test.mjs` renders the page and looks the buttons up by label (15 matches for "Use this take"/"Discard take" alone); the README test checks the click labels. |
| backend/test_ui_static::the_panel_and_the_page_share_the_same_modules | W | Nothing; import layout. `every_relative_import_resolves_to_a_file` fails on a broken import. |
| backend/test_ui_static::the_diff_view_draws_text_nodes_only_and_the_takes_are_in_recordings_not_a_tab | D, W | `no_module_writes_html_or_runs_a_string_or_calls_fetch_itself` loops over every module including `diff.mjs`; the tab layout half is layout. |
| backend/test_ui_static::the_page_prefix_is_the_proxy_prefix_and_media_links_use_it | D | `every_backend_path_the_ui_names_goes_through_the_one_prefix` asserts the same `BASE` line; the second line was a source grep. |
| backend/test_ui_static::entry_modules_import_only_from_lib_and_library_modules_from_their_folder | W | `the_page_is_a_default_exported_function...`, `the_panel_default_exports...` and `every_relative_import_resolves_to_a_file`. |
| backend/test_routes::the_first_page_load_makes_the_one_repo_and_the_tabs_and_the_tools_see_it | D | `the_first_page_load_makes_the_repository_and_the_git_routes_then_answer` (same file), `scenes/test_scenes::the_directors_save_lands_in_the_repo_the_page_shows_whatever_the_chat_folder`, `settings/test_settings::an_unknown_check_or_extra_key_is_a_400` (the 400 on the removed check). |
| tools/test_desk_tools::every_tool_survives_empty_wrong_extra_and_missing_arguments (21 ids) | D | `tools/test_scene_tools::a_bad_argument_shape_is_refused_for_every_tool_and_never_raises` loops over the same tools with the same bad shapes through `tools.call`. |
| tools/test_help_tool::the_help_tool_is_read_only_and_listed_for_auto_approval | D | `every_auto_approved_tool_exists_and_is_read_only` checks both directions for every tool. |
| tools/test_scene_tools::a_server_started_in_a_code_repository_leaves_it_untouched | D | `scenes/test_repo::a_foreign_repository_and_a_plain_folder_use_the_one_scenes_repository` (same server, snapshot compared) and `a_foreign_repository_is_never_touched_and_the_one_repo_is_used`. |
| tools/test_scene_tools::a_server_in_a_linked_worktree_saves_there_and_says_linked | D | `scenes/test_repo::a_bot_checkout_saves_on_its_own_version_and_main_is_not_touched` (same MCP path) and `the_server_resolves_the_project_from_the_main_checkout_a_subfolder_and_a_worktree`. |
| tools/test_scene_tools::a_version_name_that_does_not_match_gives_wrong_branch_and_saves_nothing | D | `scenes/test_repo::wrong_branch_is_refused_with_the_current_version`, `scenes/test_scenes::a_save_on_the_wrong_branch_does_nothing`, `scenes/test_takes::a_save_or_render_that_names_the_wrong_branch_does_nothing`. |
| tools/test_scene_tools::test_daily_prompt_and_help_answer (kept as `the_daily_prompt_tool_answers_with_the_day_of_twelve`) | D | The two `art98_help` lines were covered by `test_help_tool::the_tool_answers_with_the_topic_and_text_and_refuses_an_unknown_one`. The daily prompt line stays: it is the only call of that tool. |
| render/test_contact_sheet::the_helper_refuses_a_bad_count_too | H | `a_count_below_two_or_above_twelve_is_refused` goes through the tool into the helper. |
| render/test_contact_sheet::the_tool_is_read_only_and_listed_for_auto_approval | D | `test_help_tool::every_auto_approved_tool_exists_and_is_read_only`. |
| render/test_render::the_launcher_is_detected_with_shutil_which | D | `build_makes_the_uv_command_when_uv_is_on_the_path` and `without_uv_on_the_path_the_python_launcher_is_used` fail if detection breaks. |
| render/test_render::the_gif_quality_sets_the_render_child_options (2 ids) | D | `build_makes_the_python_command_with_the_gif_options` asserts the argv; `config::each_gif_quality_maps_to_its_fps_scale_and_colours` holds the table; `test_render::the_render_server_path_makes_the_gif_from_the_gif_quality` holds the three qualities. |
| render/test_render::the_test_renderer_writes_a_gif_and_a_sidecar_through_the_same_rules | D | `a_clean_scene_renders_into_a_folder_named_by_its_commit_with_a_sidecar`, `the_same_commit_renders_again_and_says_replaced`, `the_render_tool_returns_the_files_the_commit_and_the_branch`. |
| render/test_render::captures_module_is_used_by_the_runner_only_for_full_renders | D | `a_full_render_records_a_capture_and_a_section_render_then_passes` records and then checks the same key. |
| render/test_queue::the_default_estimate_is_sixty_seconds | W | `the_estimate_sums_the_medians_ahead_plus_its_own`; the constant itself is a number nobody depends on. |
| scenes/test_captures::the_record_holds_the_commit_and_two_digests | W | `the_record_belongs_to_one_checkout_and_one_scene_file` and the stale tests fail when the stored fields are wrong. |
| scenes/test_media::the_media_folders_are_made_on_first_use | W | Every listing and recording test creates its folders through the same call. |
| scenes/test_takes::no_call_ever_moves_the_main_checkout_off_main | D | `scenes/test_repo::the_main_checkout_never_leaves_main_through_any_call` does the same loop and adds use and discard and the refused forms. |
| scenes/test_repo::the_page_and_the_director_see_the_same_project | D | `scenes/test_scenes::the_directors_save_lands_in_the_repo_the_page_shows_whatever_the_chat_folder` (same save, same `/projects` assertions). |
| scenes/test_repo::a_take_is_made_saved_rendered_used_and_discarded | D | Each step has its own test (`a_take_is_a_linked_checkout...`, `use_take_fast_forwards...`, `discard_take_removes...`); the whole week is `bots_agents/test_bots::a_week_with_the_fake_desk_take_save_render_takes_use_and_discard`. |
| desk/test_fake_desk::a_screenshot_is_a_640_by_480_png_with_the_size_read_from_the_header | L | Tests the fake. `tools/test_desk_tools::a_screenshot_returns_the_text_and_one_png` fails if the fake's picture is wrong. |
| desk/test_fake_desk::a_click_moves_the_pointer_in_the_picture | L | Tests the fake. `test_desk_tools::every_action_tool_answers_with_its_keys`. |
| desk/test_fake_desk::a_click_outside_the_screen_is_refused_with_the_screen_size | L | The adapter's own rule: `desk/test_art98_api::a_click_outside_the_guest_screen_names_its_size` and `test_desk_tools::a_click_outside_the_screen_says_the_screen_size`. |
| desk/test_fake_desk::opening_a_program_adds_a_window_and_a_different_picture | L | `test_desk_tools::every_action_tool_answers_with_its_keys` and `test_art98_api::open_spawns_and_lists_windows...`. |
| desk/test_fake_desk::typed_text_shows_in_the_picture_and_a_bad_character_is_refused_before_a_session | L | `test_desk_tools::typing_an_accented_letter_is_refused_before_any_key`, `test_art98_api::a_character_the_keyboard_cannot_type_is_refused_before_any_attach`. |
| desk/test_fake_desk::good_keys_are_accepted_or_empty_refused (4 ids) | L | `test_art98_api::the_actions_press_and_pace_keys_as_art98_does`; `test_desk_tools::every_action_tool_answers_with_its_keys`. |
| desk/test_fake_desk::an_unknown_key_name_is_refused_before_any_session | L | `test_art98_api::an_unknown_key_name_is_refused_before_any_attach`. |
| desk/test_fake_desk::revert_clears_windows_and_puts_the_pointer_back | L | `test_desk_tools::the_action_log_lists_actions_oldest_first_and_a_revert_clears_it`, `test_release::*`. |
| desk/test_fake_desk::status_says_running_without_a_session | L | `test_desk_tools::status_through_the_fake_desk_reports_running_and_never_the_token`, `test_vmstate::an_idle_desk_is_running_with_no_word_about_a_test_double`. |
| desk/test_fake_desk::the_call_log_records_each_method | L | `test_desk_tools::win32_is_disabled_by_default_and_the_fake_sees_no_call` reads `fake.calls` and fails if the log is empty or wrong. |
| desk/test_activity::mark_leaves_no_temporary_file | H | `mark_then_read_returns_the_record_and_clear_removes_it` and `a_damaged_file_reads_as_no_record` fail if the write breaks; a leftover temp name is not read by anything. |
| desk/test_live::the_setting_for_an_outside_address_is_refused_by_the_settings_check | D | `settings/test_config::vnc_address_must_be_loopback` and the `vnc_address` case in `a_wrong_type_or_value_adds_one_problem_and_keeps_the_default`. |
| desk/test_vmstate::the_strip_words_follow_the_backend_state_words | W | Source grep of `status.mjs`; `ui/test/status.test.mjs` (21 tests) runs the same mapping. |
| bots_agents/test_agents::the_prompt_is_about_twenty_five_lines_or_less | W | Nothing; a length. |
| bots_agents/test_agents::the_director_mounts_no_other_servers | D | `docs_repo/test_manifest::no_agent_has_a_shell_file_or_web_tool` asserts `includeMcpJson is False` for every agent; `the_director_has_exactly_these_tools...` fixes the tool list. |
| bots_agents/test_agents::every_resource_names_a_skill_the_app_ships | D | `docs_repo/test_manifest::every_agent_resource_names_a_skill_the_app_ships` (same loop over all agents). |
| bots_agents/test_agents::the_manifest_lists_the_director_and_the_name_matches_the_file | W | `test_manifest::every_path_the_manifest_names_exists` and `tools/check_manifest.py`. |
| bots_agents/test_agents::crews_agent_checker_finds_nothing_* (3 tests) | D | `test_manifest::crews_own_validators_accept_the_manifest_and_agents` runs Crew's checker over every agent (these three skipped without `kiro_crew` in the test interpreter). |
| bots_agents/test_agents::the_workers_resources_name_the_scene_and_studio_skills | W | `test_manifest::every_agent_resource_names_a_skill_the_app_ships`. |
| bots_agents/test_agents::an_agent_prompt_denies_the_demo_desk_and_trusts_the_tools (3 ids) | W | Exact prompt sentences. The behaviour is in code: `config::there_is_no_desk_setting_and_no_variable_brings_it_back`. |
| bots_agents/test_agents::a_skill_says_the_status_is_the_only_source_of_truth (4 ids) | W | Same exact sentence in four skills. |
| bots_agents/test_bots::the_zip_is_sorted_stamped_deflated_without_folders_and_with_json_in_two_spaces | W | `the_tiny_bot_builds_twice_to_the_same_bytes` fails if the build is not reproducible; `the_studio_file_holds_only_the_allowed_entries` fixes the entries. |
| bots_agents/test_bots::same_bundle_ignores_the_compressed_stream_but_not_the_content | H | `check_says_whether_the_committed_file_matches` goes through `main --check` into `same_bundle` for a match and a mismatch. |
| bots_agents/test_bots::the_two_crons_are_message_crons_with_five_fields_and_no_timezone | W | `the_studio_card_has_the_goal_two_crons_one_skill_and_nothing_left_out` runs Crew's reader and checks both crons. |
| bots_agents/test_bots::the_skill_in_the_bundle_is_the_apps_own_skill | D | `a_link_file_copies_the_apps_own_skill_so_the_two_never_drift` and `the_committed_studio_file_is_what_the_builder_makes`. |
| bots_agents/test_bots::the_studio_help_topic_returns_the_skill_text | D | `test_help_tool::each_topic_returns_its_skill_body_without_the_front_matter[studio]`. |
| bots_agents/test_prompts::today_is_the_default | W | `a_date_always_gives_the_same_prompt_and_consecutive_days_differ`; the default date is a one-line fallback. |
| bots_agents/test_request_desk::the_requests_profile_serves_exactly_the_four_tools | D | `the_server_lists_four_tools_and_calls_to_any_other_tool_are_unknown` (wire) and `test_agents::the_desk_agents_allowed_tools_are_exactly_the_four...` (asserts `profile_tools("requests") == REQUEST_TOOLS`). |
| bots_agents/test_request_desk::the_help_tool_of_the_requests_server_answers_only_templates | D | `test_help_tool::the_requests_server_refuses_every_other_topic` and `the_templates_topic_is_a_choice_of_the_help_tool_on_both_servers`. |
| bots_agents/test_skills::the_studio_skill_is_shipped_with_the_right_front_matter | W | `every_skill_has_the_four_front_matter_keys_and_is_never_always_on` (name equals folder) and `test_manifest::every_path_the_manifest_names_exists`. The trigger list is wording. |
| bots_agents/test_skills::the_skills_say_the_guest_has_no_network_and_no_audio_and_only_base_programs | W | Phrase grep. |
| bots_agents/test_skills::the_briefs_use_the_tools_the_design_gives_each_role | W | `each_brief_starts_with_the_two_lines_and_names_only_desk_tools` still fails on a tool that does not exist. Which tool each role uses is a design choice, not a contract. |
| bots_agents/test_templates::the_embedded_variant_differs_from_the_template_in_the_one_fields_line (4 ids) | W | `the_embedded_variant_for_a_render_server_reads_the_same_fields_without_a_file` runs the built scene; `request_desk::an_injection_string_in_the_server_variant_is_a_string_literal_and_nothing_else` checks the one differing statement through the AST. |
| docs_repo/test_manifest::the_icon_is_the_same_bytes_every_time_it_is_drawn | W | `the_icon_is_a_256_pixel_png` stays. The generator's determinism is not a contract. |
| docs_repo/test_manifest::every_skill_has_the_four_front_matter_keys | D | `bots_agents/test_skills::every_skill_has_the_four_front_matter_keys_and_is_never_always_on` (stricter: exact key set, name equals folder). |
| docs_repo/test_manifest::the_desk_agent_is_listed_and_mounts_only_the_requests_server | D | `test_agents::the_desk_agent_mounts_only_the_requests_server_and_thinking`. |
| docs_repo/test_manifest::the_four_templates_are_files_of_the_app_and_the_manifest_adds_no_root_build_file | D | `test_templates::there_are_exactly_the_four_templates_and_no_other_file`; `test_repo_rules::no_build_file_sits_at_the_repository_root` and `there_is_no_top_level_data_folder`. |
| docs_repo/test_readme::the_security_notes_name_the_owner_principal_and_the_owner_only_list | W | Phrase grep of `docs/security.md`. `the_security_notes_exist_and_name_the_token_the_render_and_the_git_rules` stays. The owner-only rule itself: `backend/test_auth` and `test_owner_routes`. |
| docs_repo/test_readme::the_security_notes_say_what_a_studio_workers_can_and_cannot_do | W | Phrase grep of `docs/security.md`. |
| docs_repo/test_repo_rules::every_manifest_path_exists_when_a_manifest_is_present | D | `test_manifest::every_path_the_manifest_names_exists` (it also checks the MCP server scripts). 16.4 still has its test. |
| docs_repo/test_repo_rules::the_combine_folder_in_the_stories_is_the_one_the_code_writes | W | Greps a story file. `render/test_combine` writes and reads the folder. |
| docs_repo/test_repo_rules::no_message_in_the_package_tells_the_owner_to_run_a_config_command | D, W | `test_desk_tools::a_refusal_names_the_settings_tab_label_and_never_a_cli_command` checks the messages that reach the agent; the removed test grepped source lines. |
| settings/test_config::the_advanced_and_limits_settings_are_marked_as_collapsed_parts | W | Layout of the settings page. |
| settings/test_settings::every_setting_has_a_plain_label_and_one_short_help_sentence | W | Length and wording of help strings. |
| settings/test_settings::every_settings_group_with_checks_in_the_page_includes_the_request_desk | W | Source grep of `settings.mjs`; `the_request_desk_check_says_what_it_can_do_in_one_sentence` runs the check. |

Also trimmed (not removed): `docs_repo/test_readme::the_manual_check_has_a_section_for_each_shipped_sprint` no longer
counts 24, 14, 10, 12 and 7 rows or numbered steps (W). It still checks that each shipped sprint has both sections and a
first row.

## Cases removed from parametrised tests

The test stays; only the listed cases go. The test keeps at least one case per branch.

| File::test | Removed cases | Rule | Why a kept case still fails for the same bug |
| --- | --- | --- | --- |
| scenes/test_gitcmd::a_refused_form_raises_before_any_process_starts (25 of 90) | `reset HEAD~1`, `checkout -- x`, `branch -d x`, `tag -d v1`, `prune`, `filter-branch`, `mv`, `cherry-pick`, `apply`, `am`, `submodule update`, `clone`, `pull`, `update-ref -d`, `reflog expire`, `push -f`, `push --all`, `push --mirror`, `push --tags`, `commit -a ... -- a`, `add .`, `init -b other`, `merge --no-ff`, `switch -C`, `worktree remove x` | P | A verb outside the allowlist takes one path whatever its arguments: `reset --hard`, `rebase`, `checkout main`, `stash`, `gc`, `rm`, `tag v1`, `branch -D x` stay. For flags, `push --force`, `push --delete`, the `+refspec` and the plain `push origin main` stay; `commit -m`, `commit --amend`, `add -A`, `init`, `merge other`, `switch --detach` stay. |
| scenes/test_gitcmd::valid_rev_refuses_unsafe_values (3 of 13) | `../x`, `/abs`, `a~1` | P | Same regex, same branch as `a b`, `a:b`, `@{1}`, `a..b`. |
| scenes/test_gitcmd::valid_path_refuses_unsafe_values (2 of 11) | `:(top)x`, `a\b` | P | Same `_PATHSPEC_BAD` set as `*.py`. |
| scenes/test_gitcmd::a_repo_config_that_could_run_a_program_is_unsafe (1 of 7) | `diff.x.textconv` | P | Same pattern group as `diff.x.command`. |
| backend/test_routes::a_dotted_slashed_hidden_or_unknown_path_is_404 (5 of 11) | `.../abcdef012345/..`, `/scenes/%2e%2e`, `/scenes/a%5cb.py`, `/media/screenshots/.x.png`, `/nothing/here` | P | The route table and `check_name` reject them in the same place as the six that stay (dot, encoded slash, hidden file, unknown folder, unknown path). `scenes/test_paths` holds the name rules. |
| backend/test_routes::a_bad_revision_is_400_on_every_route_that_takes_one and ::the_source_route_refuses_a_bad_ref (5 of 8 each, 10 ids) | `@{1}`, `a%20b`, `--all`, `HEAD~1`, `a:b` | P | `gitcmd.valid_rev` is unit-tested with 10 values; the routes keep `-x`, `a..b`, `nobranch` to show the 400 and `bad_rev` mapping. |
| backend/test_routes::a_history_commit_filter_must_be_hex_of_seven_to_forty_digits (3 of 6) | `-x`, `a..b`, `main` | P | `xyz1234` (not hex), `abc` (too short), 41 digits (too long) cover each branch of the pattern. |
| backend/test_git_buttons::git_diff_refuses_an_unsafe_or_missing_revision_with_400 (3 of 6) | `@{1}`, `a%20b`, `--output=x` | P | Same as above; `-x`, `a..b`, `nobranch` stay. |
| backend/test_git_buttons::use_take_refuses_a_name_that_is_not_an_existing_take (3 of 7) | `a..b`, `@{1}`, `a b` | P | `-x`, `nobranch`, `HEAD`, `abcdef1234` (a real-looking commit that is not a take) stay. |
| backend/test_owner_routes::settings_refuse_an_unknown_key_a_bad_value_and_an_unsafe_url (3 of 8) | `remote_url --upload-pack=x`, `allow_render "maybe"`, `problems []` | P | `ext::` url stays and `config::an_unsafe_remote_url_is_refused` holds all url forms; `live_interval_ms 5` is the bad value; `no_such_setting` is the unknown key. |
| tools/test_help_tool::an_unknown_topic_is_refused (2 of 5) | `""`, `5` | P | `None`, `../scenes`, `template` stay; same `bad_arguments` branch. |
| render/test_contact_sheet::a_count_below_two_or_above_twelve_is_refused (2 of 5) | `-3`, `100` | P | `0`, `1`, `13` cover both edges. |
| render/test_contact_sheet::a_path_as_the_ref_is_refused (3 of 5) | `../x.mp4`, `{SHA}/../x.mp4`, `""` | P | `scenes/test_paths::a_bad_recording_ref_is_refused` (12 cases) is the validator test; `/etc/passwd` and `clip.mp4` stay. |
| render/test_combine::a_bad_recording_ref_is_refused (3 of 5) | `../a.mp4`, `zz/a.mp4`, `{SHA}/a.txt` | P | Same validator, same mapping to `bad_arguments`. |
| render/test_combine::a_size_out_of_range_is_refused (3 of 7) | `16x15`, `100x2161`, `10x` | P | `15x16` and `3841x100` are the two edges, `big` the bad shape, `0x0` zero. |
| render/test_combine::a_bad_output_name_is_refused (2 of 5) | `a/b.mp4`, `.x.mp4` | P | `check_name` rules are in `test_paths`; `../x.mp4` and `x.avi`, `x.part.mp4` stay. |
| scenes/test_paths::a_bad_scene_name_is_refused (2 of 14) | `a\nb.py`, `5` | P | `a\x00b.py` is the control character, `None` the non-string. |
| scenes/test_paths::a_bad_recording_ref_is_refused (3 of 12) | `0123456789abc/x.mp4`, `combined/a/b.mp4`, `combined/.x.mp4` | P | `0123456789a/x.mp4` (short), `combined/../x.mp4`, `combined/x.txt` stay. |
| scenes/test_scenes::a_name_that_shadows_a_module_or_is_unsafe_is_refused (3 of 9) | `sys.py`, `_x.py`, `a.b.py` | P | `random.py`, `art98.py`, `helpers.py` cover the shadow check; `../x.py`, `a b.py`, `x.txt` the unsafe one. |
| scenes/test_takes::diff_refuses_a_revision... (4 of 8) | `--output=x`, `@{1}`, `main take/a`, `~1` | P | `valid_rev` unit cases; `-x`, `main..take/a`, `nobranch`, a 40-character unknown commit stay. |
| scenes/test_takes::diff_refuses_a_path_that_leaves_the_repository (3 of 6) | `-x`, `a b/../c`, `a*` | P | `valid_path` unit cases; `../x`, `/etc/passwd`, `.git/config` stay. |
| scenes/test_takes::a_take_name_outside_the_pattern_is_refused (3 of 7) | `a b`, `a..b`, `é` | P | `""`, `A`, `a/b`, 41 characters cover the pattern's branches. |
| scenes/test_takes::deliver_takes_bare_names_only (2 of 6) | `a/b.gif`, `""` | P | `../x.gif`, `.x.gif`, `x.png`, NUL stay. |
| desk/test_fake_desk::translate_maps_art98_errors_by_class_name_and_module (3 of 10) | `KeyError`, `TypeError`, the bridge subclass | P | `ValueError` is the same `bad_arguments` branch; `QemuError` the same `guest_error` branch. |
| desk/test_vnc::an_address_outside_loopback_is_refused (3 of 6) | `192.168.1.5`, `8.8.8.8`, `:0` | P | `10.0.0.1`, a host name, `x` stay; `test_live` checks nothing connects. |
| desk/test_vnc::a_loopback_address_is_accepted (2 of 5) | `localhost:5901`, `127.0.0.2:7` | P | `127.0.0.1`, `[::1]` and the numeric form stay. |
| settings/test_config::a_wrong_type_or_value_adds_one_problem_and_keeps_the_default (2 of 8) | `allow_render ["yes"]`, `art98_dir 7` | P | `allow_render "maybe"` and `art98_dir "relative/path"` hit the same branches. |
| settings/test_config::an_unsafe_remote_url_is_refused (1 of 8) | `ext::x` | P | `ext::sh -c x`. |
| settings/test_config::the_four_remote_forms_are_accepted (2 of 4) | `ssh://git@host/a/b`, `/srv/repo.git` | P | `https://` and `git@host:` stay. |
| bots_agents/test_request_desk::a_good_or_boundary_value_is_accepted_and_kept_as_written (4 of 9) | notepad `"a"`, message-box `question/yes-no`, calculator `7`, `1+2-3*4` | P | The 120-character, hostile-character, 40/120 boundary, 99-digit and shape cases stay. |
| bots_agents/test_request_desk::a_bad_value_is_refused_with_bad_fields... (11 of 37) | `\t`, `\x7f`, `\n`, trailing space, `TEAL`, `None`, list, missing `text`, `+1`, `1\n`, colour `orange` | P | Same validators: control characters (`\x01`), leading space, enum (`pink`), missing key (`{"text": "hi"}`), type (`5`), calculator shape (`1+`, `12 + 30`), shape enum (`cube`). |
| bots_agents/test_request_desk::an_injection_string_leaves_the_copied_scene_identical... and ::...server_variant_is_a_string_literal... (5 of 9 each, 10 ids) | `'''; raise SystemExit`, `%s`, `$(id)`, `{FIELDS[text]} %(text)s ${HOME} \`id\``, `\" \\" \n` | P | The text is never part of the scene source in the copy path and is `json.dumps`-ed in the server path; `"""`, `{x}`, the `os.system` string and 40 backslashes cover quote, brace, code and escape. The hostile text also goes through `a_request_with_a_hostile_text_runs_the_template_copy...`. |
| bots_agents/test_request_desk::a_requester_name_that_is_not_printable_ascii_up_to_60_is_refused (2 of 5) | `" ann"`, `"a\nb"` | P | `""`, 61 characters, `é` stay. |
| bots_agents/test_request_desk::an_unknown_template_is_refused (3 of 6) | `Notepad-Says`, `3`, `shell` | P | `""`, `../notepad-says`, `None`. |
| bots_agents/test_request_desk::fields_that_are_not_an_object_are_refused (2 of 4) | `["text","backdrop"]`, `5` | P | `None` and a string. |
| bots_agents/test_templates::the_rules_catch_what_a_template_may_not_contain (8 of 15) | `exec`, `eval`, `compile`, `from os import path`, `getattr`, `Path('/etc/passwd')`, `'%s' % FIELDS`, `subprocess.run` | P | This tests the file's own `violations()` helper. One case per rule family stays: `import os`, `from art98 import anim`, `__import__`, `open`, `Path(__file__).with_name`, f-string, `.format`. |
| docs_repo/test_hooks::a_command_that_breaks_a_run_rule_is_refused (4 of 13) | `uv run art98 up`, `cd x && art98 vm stop`, `git switch -c other`, `bash <<EOF art98 up` | P | One case per rule in `GUARD_RULES` stays (art98, docker, kirocrew, git with and without `-C`, `work/`, art98-scenes) plus the heredoc forms. |
| docs_repo/test_hooks::the_text_of_a_file_written_with_cat_or_tee_is_not_a_command (2 of 7) | `tee notes.md <<EOF`, `git log --oneline -5` | P | `cat > ... <<EOF` and `git status --short` hit the same branches. |
| docs_repo/test_hooks::python_code_that_starts_no_process_is_text_not_a_command (2 of 3) | the `uv run ... python` and `python3.12 <<'X'` cases | P | Same `_PYTHON` branch as the case that stays. |
| docs_repo/test_hooks::python_code_that_can_start_a_process_is_still_checked (2 of 5) | `os.popen`, `exec(...)` | P | `_SPAWNS` is one alternation; `subprocess`, `__import__` and the `| sh` pipe stay. |

## Wanted to remove, kept

- `scenes/test_gitcmd` remaining 65 refused forms: a refused form is a safety gate, and each kept case is a different
  flag or argument rule inside a verb that is partly allowed (`push`, `fetch`, `worktree`, `config`, `diff`, `log`).
- `tools/test_desk_tools::the_token_never_appears_in_a_result_even_when_a_message_carries_it` (7 ids): redaction is
  in one place, but the owner named secret redaction as keep.
- `desk/test_fake_desk::busy_for`, `fail_next`, `entered_and_exited` and `slow`: they test the fake, but Requirement
  16.2 names them.
- The CSS colour and font tests in `test_ui_static`: exact CSS values, but Requirement 13.1 lists them.
- `docs_repo/test_repo_rules::nothing_the_owner_sees_names_a_demo_desk`: a source grep, but Requirement 5.13 names it.
- `docs_repo/test_readme` clicks, approval, request desk and error-code tests: Requirements 1, 8.5, 21.6, 21.7, 22.7
  and 22.8 say what the README must say.
- `bots_agents/test_templates` colour-table and scene-class tests (4 ids each): each runs on a different template file.
- `backend/test_routes` caching and logging tests (`a_plain_200_answer_is_not_logged`, one in fifty polls): small
  and cheap, and the log is where refused requests are found.

## Requirement -> tests

Folder names are under `tests/`. `ui/test/*.mjs` is run by `node --test` and by `backend/test_ui_node.py`.

| Requirement | Tests |
| --- | --- |
| 1 Install | `docs_repo/test_repo_rules` (no root build file, no `data/`, no vendored art98, kirobot files only under `bots/`), `test_readme::the_readme_has_both_install_routes...`, `test_manifest` |
| 2 Find art98 | `desk/test_art98_api` (settings, conflicts, newer Python), `desk/test_art98_contract` (needs `ART98_DIR`) |
| 3 Attach and release | `desk/test_release`, `desk/test_art98_api`, `desk/test_fake_desk` (enter and exit counts) |
| 4 Settings, token, gates | `settings/test_config`, `settings/test_settings`, `desk/test_gates`, `desk/test_art98_api` (token source, `work/` untouched), `tools/test_desk_tools` (token scrubbed) |
| 5 Look at and drive the desktop | `tools/test_desk_tools`, `desk/test_art98_api`, `desk/test_action_log`, `tools/test_mcp_wire`; 5.13 demo desk: `settings/test_config`, `docs_repo/test_repo_rules::nothing_the_owner_sees_names_a_demo_desk` |
| 6 `art98_win32` | `tools/test_desk_tools::win32_*`, `desk/test_gates` |
| 7 Scene files and media | `scenes/test_scenes`, `scenes/test_media`, `scenes/test_paths`, `scenes/test_captures`, `tools/test_scene_tools` |
| 8 Render | `render/test_render`, `render/test_queue`, `desk/test_gates` (approvals), `desk/test_activity`, `backend/test_owner_routes` |
| 9 Combine | `render/test_combine`, `render/test_contact_sheet` |
| 10 Director and skills | `bots_agents/test_agents`, `bots_agents/test_skills`, `bots_agents/test_prompts`, `tools/test_help_tool` |
| 11 Dashboard | `backend/test_routes`, `backend/test_owner_routes`, `backend/test_git_buttons`, `backend/test_ui_static`, `ui/test/page.test.mjs`, `format`, `diff`, `status` |
| 12 Live view | `desk/test_live`, `desk/test_vnc`, `backend/test_routes` (ranges), `ui/test/live.test.mjs` |
| 13 Windows 98 look | `backend/test_ui_static` (colours, font stack, `a98` classes, buttons with text), `docs_repo/test_repo_rules` (no asset, no `@font-face`, no `url(`) |
| 14 Backend | `backend/test_auth`, `backend/test_routes`, `backend/test_owner_routes` |
| 15 Crew features | `docs_repo/test_manifest`, `desk/test_vmstate`, `bots_agents/test_prompts` |
| 16 Tests and manual check | `desk/test_fake_desk`, `docs_repo/test_hooks`, `docs_repo/test_repo_rules`, `docs_repo/test_readme` (manual check sections) |
| 18 Scenes repository | `scenes/test_repo`, `scenes/test_gitcmd`, `backend/test_git_buttons`, `scenes/test_scenes` |
| 19 Takes and worktrees | `scenes/test_takes`, `scenes/test_repo`, `tools/test_scene_tools` |
| 20 One queue | `render/test_queue`, `render/test_render` (queue turn), `bots_agents/test_request_desk` (queue and caps) |
| 21 Studio bot | `bots_agents/test_bots`, `bots_agents/test_skills` (briefs), `bots_agents/test_agents`, `docs_repo/test_readme` |
| 22 Request desk | `bots_agents/test_request_desk`, `bots_agents/test_templates`, `bots_agents/test_agents`, `docs_repo/test_readme` |
| 23 Regression keeper (optional) | none; the bot is optional and not shipped |
| 24 Settings in one place | `settings/test_settings`, `settings/test_config` |
| 25 Render on a server | `render/test_remote`, `settings/test_settings` (server check, headers), `bots_agents/test_request_desk` (server variant) |
