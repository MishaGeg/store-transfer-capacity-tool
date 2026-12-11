def test_vendored_sheetjs_is_served(client):
    # The planner reads NAV files with this library; a missing file breaks the drop silently.
    response = client.get("/static/vendor/xlsx-0.20.3.mini.min.js")

    assert response.status_code == 200
    assert response.data.startswith(b"/*! xlsx.js")
    response.close()
