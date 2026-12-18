"""Phase 4 Features 1 & 2 tests: DEMO/SIMULATED Student Activity and Activity Comparison."""

from tests.test_hod_api import _login_hod


def test_simulated_student_activity_and_comparison_authorization(client, seeded_context):
    hod_headers = {"Authorization": f"Bearer {_login_hod(client).json()['access_token']}"}
    faculty_items = client.get("/api/v1/faculty", headers=hod_headers).json()["items"]
    t_alice = next(t for t in faculty_items if t["teacher_code"] == "FAC-001")
    t_carol = next(t for t in faculty_items if t["teacher_code"] == "FAC-003")  # Section B only

    assert client.post(
        f"/api/v1/faculty/{t_alice['id']}/enable-login",
        json={"password": "FacultyPass123!"},
        headers=hod_headers,
    ).status_code == 200
    assert client.post(
        f"/api/v1/faculty/{t_carol['id']}/enable-login",
        json={"password": "FacultyPass123!"},
        headers=hod_headers,
    ).status_code == 200

    # Register 3 students in Section A
    for code, name, email in [
        ("STU-ACT-1", "Demo Student One", "demo1@classsphere.edu"),
        ("STU-ACT-2", "Demo Student Two", "demo2@classsphere.edu"),
        ("STU-ACT-3", "Demo Student Three", "demo3@classsphere.edu"),
    ]:
        res = client.post(
            "/api/v1/students",
            json={
                "student_code": code,
                "full_name": name,
                "email": email,
                "password": "StudentPass123!",
                "academic_year_id": seeded_context["year"].id,
                "department_id": seeded_context["dept"].id,
                "class_id": seeded_context["cls_y2"].id,
                "section_id": seeded_context["sec_a"].id,
            },
            headers=hod_headers,
        )
        assert res.status_code == 201

    alice_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@classsphere.edu", "password": "FacultyPass123!"},
    ).json()["access_token"]
    carol_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "carol@classsphere.edu", "password": "FacultyPass123!"},
    ).json()["access_token"]
    alice_headers = {"Authorization": f"Bearer {alice_tok}"}
    carol_headers = {"Authorization": f"Bearer {carol_tok}"}

    # 1. Empty state initially + demo notice present
    empty_res = client.get("/api/v1/faculty-portal/demo-activity", headers=alice_headers)
    assert empty_res.status_code == 200
    assert empty_res.json()["is_simulated_demo"] is True
    assert "DEMO DATA" in empty_res.json()["notice"]
    assert empty_res.json()["total"] == 0

    # 2. Generate simulated demo records for Alice's Section A students (3 * 2 = 6 rows)
    gen = client.post("/api/v1/faculty-portal/demo-activity/generate", headers=alice_headers)
    assert gen.status_code == 200
    assert gen.json()["created_count"] == 6
    assert gen.json()["is_simulated_demo"] is True

    # 3. Verify filters & labels
    act_list = client.get("/api/v1/faculty-portal/demo-activity", headers=alice_headers).json()
    assert act_list["total"] == 6
    assert all(item["is_simulated"] is True and "DEMO DATA" in item["data_source"] for item in act_list["items"])

    # 4. Comparison endpoint summarizes simulated dataset cleanly
    comp = client.get("/api/v1/faculty-portal/activity-comparison", headers=alice_headers).json()
    assert comp["is_simulated_demo"] is True
    assert comp["total_records"] == 6
    assert comp["insufficient_data_for_percentages"] is False
    assert len(comp["by_student"]) == 3

    # Filtering down to 1 student (< 5 records) suppresses misleading overall percentages
    one_stu_id = act_list["items"][0]["student_id"]
    filtered_cat = client.get(
        "/api/v1/faculty-portal/activity-comparison",
        params={"category": "Attentive"},
        headers=alice_headers,
    ).json()
    assert filtered_cat["insufficient_data_for_percentages"] is True
    assert all(c["percentage"] is None for c in filtered_cat["category_distribution"])

    # 5. Unassigned section access is strictly forbidden (403)
    assert (
        client.get(
            "/api/v1/faculty-portal/demo-activity",
            params={"section_id": seeded_context["sec_a"].id},
            headers=carol_headers,
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/faculty-portal/activity-comparison",
            params={"section_id": seeded_context["sec_a"].id},
            headers=carol_headers,
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/faculty-portal/demo-activity",
            params={"student_id": one_stu_id},
            headers=alice_headers,
        ).status_code
        == 200
    )
