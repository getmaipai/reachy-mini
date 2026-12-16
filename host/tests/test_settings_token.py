"""Settings-token creation, validation, and abuse limits."""

from maipai_bot_host import local_guard


def test_token_file_is_private_and_stable(tmp_path):
    auth = local_guard.SettingsAuth(tmp_path / "token")
    assert (tmp_path / "token").stat().st_mode & 0o777 == 0o600
    assert local_guard.SettingsAuth(tmp_path / "token").token == auth.token
    assert len(auth.token) >= 32


def test_too_many_wrong_tokens_lock_that_address_but_not_the_owners_other_device(tmp_path):
    auth = local_guard.SettingsAuth(tmp_path / "token")
    for _ in range(local_guard.TOKEN_TRIES):
        assert not auth.valid({"Authorization": "Bearer wrong"}, "", source="198.51.100.7")
    assert not auth.valid({"Authorization": f"Bearer {auth.token}"}, "", source="198.51.100.7")
    assert auth.valid({"Authorization": f"Bearer {auth.token}"}, "", source="192.0.2.44")


def test_a_token_with_non_ascii_characters_is_a_counted_failure_not_a_crash(tmp_path):
    auth = local_guard.SettingsAuth(tmp_path / "token")
    for _ in range(local_guard.TOKEN_TRIES):
        assert not auth.valid({"Authorization": "Bearer t\u00f6ken\u202e"}, "", source="198.51.100.7")
    assert not auth.valid({"Authorization": f"Bearer {auth.token}"}, "", source="198.51.100.7")


def test_the_total_of_wrong_tries_is_bounded_across_addresses(tmp_path):
    auth = local_guard.SettingsAuth(tmp_path / "token")
    for number in range(local_guard.TOKEN_TRIES_TOTAL):
        auth.valid({"Authorization": "Bearer wrong"}, "", source=f"198.51.100.{number % 250}.{number}")
    assert not auth.valid({"Authorization": f"Bearer {auth.token}"}, "", source="192.0.2.1")


def test_a_fresh_link_wins_over_an_old_cookie(tmp_path):
    auth = local_guard.SettingsAuth(tmp_path / "token")
    assert auth.valid({"Cookie": "maipai_settings=stale"}, f"token={auth.token}")
