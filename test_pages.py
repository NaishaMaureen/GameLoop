"""Every main page should render, including when the shop has no rows yet."""


def test_authenticated_pages_render(logged_in):
    paths = [
        "/",
        "/games/",
        "/games/lookups",
        "/games/new",
        "/customers/",
        "/customers/new",
        "/inventory/",
        "/inventory/new",
        "/rentals/",
        "/rentals/?view=overdue",
        "/rentals/?view=returned",
        "/rentals/?view=all",
        "/rentals/new",
        "/analytics/",
        "/analytics/sql",
        "/does-not-exist",
    ]
    for path in paths:
        response = logged_in.get(path, follow_redirects=True)
        if path == "/does-not-exist":
            assert response.status_code == 404
            assert b"not in GameLoop" in response.data
        else:
            assert response.status_code == 200, path
