from tests.factories import make_copy, make_game, make_genre, make_platform


def test_game_can_be_created(logged_in):
    genre_id = make_genre("Racing")
    platform_id = make_platform("PlayStation 5")
    response = logged_in.post(
        "/games/new",
        data={
            "title": "Neon Racer",
            "release_year": "2023",
            "genre_id": genre_id,
            "platform_id": platform_id,
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Neon Racer" in response.data
    assert b"Racing" in response.data


def test_blank_release_year_is_stored_as_null(logged_in):
    genre_id = make_genre("Adventure")
    platform_id = make_platform("PlayStation 4")
    response = logged_in.post(
        "/games/new",
        data={
            "title": "Lost Cartridge",
            "release_year": "",
            "genre_id": genre_id,
            "platform_id": platform_id,
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Lost Cartridge" in response.data


def test_copy_can_be_added_and_marked_maintenance(logged_in):
    game_id = make_game()
    created = logged_in.post(
        "/inventory/new",
        data={
            "game_id": game_id,
            "copy_code": "CP-SK-01",
            "condition_rating": "Good",
            "operational_status": "Active",
        },
        follow_redirects=True,
    )
    assert created.status_code == 200
    assert b"CP-SK-01" in created.data

    from app.db import query_one

    copy = query_one("SELECT copy_id FROM Game_Copies WHERE copy_code = %s", ("CP-SK-01",))
    updated = logged_in.post(
        f"/inventory/{copy['copy_id']}/edit",
        data={"condition_rating": "Fair", "operational_status": "Maintenance"},
        follow_redirects=True,
    )
    assert updated.status_code == 200
    assert b"Maintenance" in updated.data
    listed = logged_in.get("/inventory/?availability=Unavailable")
    assert b"CP-SK-01" in listed.data


def test_used_genre_cannot_be_deleted(logged_in):
    genre_id = make_genre("Horror")
    make_game(title="Echo Manor", genre_id=genre_id, platform_id=make_platform("PlayStation 4"))
    response = logged_in.post(f"/games/genres/{genre_id}/delete", follow_redirects=True)
    assert response.status_code == 200
    assert b"blocked the delete" in response.data
