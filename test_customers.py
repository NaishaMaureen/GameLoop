from tests.factories import make_customer


def test_customer_can_be_created_from_the_form(logged_in):
    response = logged_in.post(
        "/customers/new",
        data={
            "full_name": "Meera Iyer",
            "email": "meera.iyer@example.com",
            "phone": "9876501005",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Meera Iyer" in response.data
    page = logged_in.get("/customers/?q=meera.iyer")
    assert b"meera.iyer@example.com" in page.data


def test_duplicate_email_is_rejected(logged_in):
    make_customer()
    response = logged_in.post(
        "/customers/new",
        data={"full_name": "Another Aisha", "email": "aisha.khan@example.com", "phone": ""},
    )
    assert response.status_code == 200
    assert b"already exists" in response.data


def test_search_does_not_treat_wildcards_as_sql(logged_in):
    make_customer(name="Meera Iyer", email="meera.iyer@example.com")
    make_customer(name="Rohan Mehta", email="rohan.mehta@example.com")
    response = logged_in.get("/customers/?q=%25' OR '1'='1")
    assert response.status_code == 200
    assert b"Rohan Mehta" not in response.data
    assert b"Meera Iyer" not in response.data


def test_customer_can_be_edited(logged_in):
    customer_id = make_customer()
    response = logged_in.post(
        f"/customers/{customer_id}/edit",
        data={"full_name": "Aisha Shah", "email": "aisha.shah@example.com", "phone": ""},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Aisha Shah" in response.data
    assert b"aisha.shah@example.com" in response.data
