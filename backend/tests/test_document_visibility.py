"""Who may see which document: viewers (own department only) and confidential documents."""

from tests.factories import (
    DEPTS,
    DOCS,
    add_user,
    change_status,
    create_department,
    create_document,
    set_department,
    signup,
)


def _ids(client, headers) -> set[str]:
    return {d["id"] for d in client.get(DOCS, headers=headers).json()["items"]}


def _can_see(client, headers, doc) -> bool:
    by_id = client.get(f"{DOCS}/{doc['id']}", headers=headers).status_code
    by_number = client.get(f"{DOCS}/by-tracking/{doc['tracking_number']}", headers=headers).status_code
    assert by_id == by_number  # both lookups follow the same rules
    in_list = doc["id"] in _ids(client, headers)
    assert in_list == (by_id == 200)  # the list agrees with the single lookup
    return by_id == 200


def test_viewers_see_only_their_departments_documents(client):
    owner = signup(client)
    h = owner["headers"]
    registry = create_department(client, h, "Registry")
    finance = create_department(client, h, "Finance")
    in_registry = create_document(client, h, department_id=registry["id"])
    in_finance = create_document(client, h, department_id=finance["id"])

    viewer = add_user(client, h, "viewer")
    assert _ids(client, viewer["headers"]) == set()  # no department yet -> sees nothing
    assert not _can_see(client, viewer["headers"], in_registry)

    set_department(client, h, viewer["id"], registry["id"])
    assert _can_see(client, viewer["headers"], in_registry)
    assert not _can_see(client, viewer["headers"], in_finance)


def test_confidential_hidden_from_unrelated_users(client):
    owner = signup(client)
    h = owner["headers"]
    dept = create_department(client, h, "Legal")
    creator = add_user(client, h, "staff")
    set_department(client, h, creator["id"], dept["id"])
    outsider = add_user(client, h, "staff")
    same_dept_staff = add_user(client, h, "staff")
    set_department(client, h, same_dept_staff["id"], dept["id"])
    same_dept_viewer = add_user(client, h, "viewer")
    set_department(client, h, same_dept_viewer["id"], dept["id"])

    secret = create_document(client, creator["headers"], "Secret", is_confidential=True)
    public = create_document(client, creator["headers"], "Public")

    for person in (outsider, same_dept_staff, same_dept_viewer):
        assert not _can_see(client, person["headers"], secret)
        r = client.get(f"{DOCS}/{secret['id']}", headers=person["headers"])
        assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
        # can't act on it either (looks missing)
        assert change_status(client, person["headers"], secret["id"], "in_review").status_code == 404
    assert client.patch(f"{DOCS}/{secret['id']}", json={"title": "x y"}, headers=outsider["headers"]).status_code == 404
    assert _can_see(client, outsider["headers"], public)
    assert _can_see(client, same_dept_viewer["headers"], public)


def test_confidential_visible_to_creator_holder_head_admin_owner(client):
    owner = signup(client)
    h = owner["headers"]
    creator = add_user(client, h, "staff")  # creator is also the first holder
    admin = add_user(client, h, "admin")
    head = add_user(client, h, "staff")
    dept = create_department(client, h, "Legal", head_user_id=head["id"])
    secret = create_document(client, creator["headers"], "Secret", is_confidential=True, department_id=dept["id"])

    for person in (creator, admin, owner, head):
        assert _can_see(client, person["headers"], secret)

    # The head of ANOTHER department can't see it
    other_head = add_user(client, h, "staff")
    create_department(client, h, "Other", head_user_id=other_head["id"])
    assert not _can_see(client, other_head["headers"], secret)

    # Removing the head removes their access (it follows the CURRENT department's head)
    client.patch(f"{DEPTS}/{dept['id']}", json={"head_user_id": None}, headers=h)
    assert not _can_see(client, head["headers"], secret)


def test_holder_can_act_on_confidential_document(client):
    owner = signup(client)
    creator = add_user(client, owner["headers"], "staff")
    secret = create_document(client, creator["headers"], "Secret", is_confidential=True)
    assert change_status(client, creator["headers"], secret["id"], "in_review").status_code == 200
