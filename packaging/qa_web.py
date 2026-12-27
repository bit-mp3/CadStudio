"""Run with the Playwright Python runtime and installed Edge, using an in-memory CAD fixture."""
import argparse
import json
from pathlib import Path
import tempfile
import threading
from playwright.sync_api import sync_playwright, expect
from qa_studio import DemoHandler, fixture, server, nano_fixture


def check(page, base, out, store):
    problems = []
    page.on("pageerror", lambda exc: problems.append(str(exc)))
    page.on("console", lambda msg: problems.append(msg.text) if msg.type == "error" else None)
    page.set_default_timeout(5000)

    def visit(path, width, height):
        page.set_viewport_size({"width":width, "height":height})
        page.goto(base+path)
        page.wait_for_load_state("networkidle")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (path, width)
    def snap(name, selector=None):
        target = page.locator(selector) if selector else page
        if out:
            target.screenshot(path=out / (name+".png"), animations="disabled")
    q = page.locator
    visit("/?compact=1", 275, 692)
    name = "Избранное · Штампы"
    star = page.get_by_role("button", name=name, exact=True)
    star.focus()
    page.keyboard.press("Space")
    expect(q("#compact-favorites .command-star")).to_have_attribute("aria-pressed","true")
    expect(q("#compact-groups [data-key=CSTSHEETSTAMP]")).to_be_focused()
    q("#compact-search").fill("обмен")
    q("#compact-results [data-key='duct:balance']").click()
    expect(q("#compact-results .command-star").first).to_have_attribute("aria-pressed","true")
    page.reload(wait_until="networkidle")
    expect(q("#compact-favorites .command-star")).to_have_count(2)
    snap("palette")
    q("#compact-favorites .command-star").first.click()
    expect(q("#compact-favorites .command-star")).to_have_count(1)
    q("#compact-favorites .command-star").first.click()
    expect(q("#compact-favorites")).to_be_hidden()
    expect(q("#compact-search")).to_be_focused()
    print("Favorites: keyboard, search, restore, remove OK")
    stamp = "/?compact=1&dialog=1&view=frames&tab=stamp"
    for width,height in [(410,650), (705,650), (1120,830)]:
        visit(stamp,width,height)
        q("#hs-toggle").click()
        expect(q("#hs-all")).to_be_enabled()
        q("#hs-all").check()
        expect(q("#hs-skip")).to_be_checked()
        expect(q("#hs-columns input[value=name]")).to_be_checked()
        assert q("#hs-side").evaluate("e => e.scrollWidth <= e.clientWidth+1")
        q("#hs-apply").click()
        expect(q("#hs-review")).to_be_visible()
        expect(q("#hs-review table")).to_have_count(3)
        expect(q("#hs-warning")).to_be_hidden()
        assert q("#hs-review").evaluate("e=> e.scrollWidth <= e.clientWidth+1")
        if width==1120:
            snap("comparison")
        page.keyboard.press("Escape")
        expect(q("#hs-review")).to_be_hidden()
        q("#hs-columns input[value=date]").check()
        q("#hs-skip").uncheck()
        q("#hs-apply").click()
        expect(q("#hs-warning")).to_be_visible()
        expect(q("#hs-confirm")).to_be_disabled()
        q("#hs-allow-clear").check()
        expect(q("#hs-confirm")).to_be_enabled()
        q("#hs-back").click()
        expect(q("#hs-allow-clear")).to_be_hidden()
        if width==1120:
            q("#hs-skip").check()
            q("#hs-columns input[value=date]").uncheck()
            q("#hs-apply").click()
            q("#hs-confirm").click()
            expect(q("#hs-status")).to_contain_text("3 из 3")
            q("#hs-all").check()
            q("#hs-apply").click()
            expect(q("#hs-status")).to_contain_text("Нет изменений")
    print("Stamps: 3 widths, preview, clear confirmation, cancel, save, recheck OK")
    balance = "/utility?tool=balance"
    visit(balance,516,818)
    expect(q("#bal-area")).to_be_enabled()
    q("#bal-area").fill("42,5")
    q("#bal-rooms").fill("2")
    q("#bal-floors").fill("12")
    q("#bal-copy").click()
    q("#bal-area").fill("39")
    expect(q("#bal-state")).to_contain_text("Сохранено")
    expect(q("#bal-result")).to_be_visible()
    page.reload(wait_until="networkidle")
    expect(q("#bal-area")).to_have_value("39")
    expect(q("#bal-flat")).to_have_value("1")
    expect(q("#bal-floors")).to_have_value("12")
    expect(q("#bal-file")).to_have_text("Корпус 2. ОВ.dwg")
    q("#bal-flat").select_option("0")
    expect(q("#bal-area")).to_have_value("42,5")
    expect(q("#bal-result")).to_be_visible()
    snap("balance")
    q("#bal-restore summary").click()
    with page.expect_download() as downloading:
        q("#bal-backup").click()
    backup = downloading.value.path()
    assert json.loads(backup.read_text(encoding="utf-8"))["sets"]["custom"]["index"]==0
    q("#bal-area").fill("17")
    expect(q("#bal-state")).to_contain_text("Сохранено")
    q("#bal-load-file").set_input_files(backup)
    q("#bal-replace").click()
    expect(q("#bal-area")).to_have_value("42,5")
    expect(q("#bal-state")).to_contain_text("Сохранено")
    visit(balance,370,680)
    expect(q("#bal-rooms")).to_have_value("2")
    expect(q("#bal-area")).to_have_value("42,5")
    q("#bal-area").fill("")
    expect(q("#bal-state")).to_contain_text("Сохранено")
    page.reload(wait_until="networkidle")
    expect(q("#bal-area")).to_have_value("")
    print("Autosave: profile, selection, raw input, backup, import and reload OK")
    for lang in ("en","ar","de"):
        store.write("language",{"language":lang})
        visit("/?compact=1",230,600)
        assert page.evaluate("document.documentElement.lang")==lang
        expect(q("#compact-groups .command-star").first).to_have_attribute("aria-pressed","false")
        visit(balance,410,690)
        assert q("#vent-body").evaluate("e=>e.scrollWidth<=e.clientWidth+1"), lang
    print("Languages: en, ar, de OK")
    store.write("language",{"language":"ru"})
    assert not problems, problems[:5]
    visit(balance,516,818)
    other = page.context.new_page()
    conflicts = []
    def conflict_response(response):
        if response.status == 409:
            conflicts.append(response.url)
    page.on("response", conflict_response)
    try:
        other.goto(base+balance,wait_until="networkidle")
        other.fill("#bal-area","23")
        expect(other.locator("#bal-state")).to_contain_text("Сохранено")
        q("#bal-area").fill("60")
        expect(q("#bal-state")).to_contain_text("другом окне")
        q("#bal-open").click()
        expect(q("#bal-open")).to_have_text("Заменить мои правки")
        q("#bal-open").click()
        expect(q("#bal-area")).to_have_value("23")
        other.fill("#bal-area","30")
        expect(other.locator("#bal-state")).to_contain_text("Сохранено")
        q("#bal-area").fill("45")
        expect(q("#bal-drop")).to_be_visible()
        q("#bal-drop").click()
        expect(q("#vent-panel")).to_be_visible()
        q("#bal-drop").click()
        expect(q("#vent-panel")).to_be_hidden()
        page.reload(wait_until="networkidle")
        expect(q("#bal-area")).to_have_value("30")
    finally:
        other.close()
        page.remove_listener("response", conflict_response)
    assert conflicts == [base + "/api/ventilation/balance-save"] * 2, conflicts
    assert len(problems) == 2 and all("409" in message for message in problems), problems
    problems.clear()
    print("Two windows: stale writer rejected, explicit reload/discard OK")

    store.write("language",{"language":"ru"})
    issue = "/?compact=1&dialog=1&view=release"
    for width,height in [(303,590),(995,675)]:
        visit(issue,width,height)
        expect(q("#rel-rows tr")).to_have_count(3)
        assert q("#release-dialog").evaluate("e=> e.scrollWidth<=e.clientWidth+1")
        if width>700:
            snap("release","#release-dialog")
        q("#rel-problems").check()
        expect(q("#rel-rows tr")).to_have_count(1)
        expect(q("#rel-count")).to_contain_text("1 / 1")
        q("#rel-problems").uncheck()
        q("#rel-all").uncheck()
        expect(q("#rel-create")).to_be_disabled()
        q("#rel-all").check()
        q("[data-mode=register]").click()
        q("#rel-plan").click()
        expect(q("#rel-diff tbody tr")).to_have_count(3)
        q("#rel-back").click()
    import sheet_excel
    import base64
    q("[data-mode=excel]").click()
    with page.expect_download() as downloading:
        q("#rel-export").click()
    exported = downloading.value.path().read_bytes()
    rows = sheet_excel.read(base64.b64encode(exported).decode())
    rows[0]["title"]="Общие данные. Изменение 1"
    rows[1]["total"]="3"
    file = sheet_excel.workbook(sheet_excel.COLS,[(row,[]) for row in reversed(rows)])
    q("#rel-file-picker").set_input_files({"name":"import.xlsx","mimeType":"application/octet-stream","buffer":file})
    expect(q("#rel-diff tbody tr")).to_have_count(2)
    snap("excel-review","#release-dialog")
    q("#rel-apply").click()
    expect(q("#rel-rows button").first).to_have_text("Общие данные. Изменение 1")
    q("[data-mode=print]").click()
    q("#rel-create").click()
    with page.expect_download(timeout=6000) as downloading:
        q("#rel-apply").click()
    from pypdf import PdfReader
    assert len(PdfReader(downloading.value.path()).pages)==3
    q("#rel-accept").click()
    expect(q("#rel-result")).to_contain_text("Выпущено листов 3")
    q("#rel-changed").check()
    q("#rel-create").click()
    q("#rel-apply").click()
    expect(q("#rel-result")).to_contain_text("изменений нет")
    print("Release UI: 303/995, review, XLSX round trip, PDF receipt and unchanged pages OK")
    for language in ("en","ar","de"):
        store.write("language",{"language":language})
        visit(issue,360,660)
        expect(q("#rel-rows tr")).to_have_count(3)
        assert q("#rel-title").inner_text() != "Выпуск комплекта"
        assert q("#release-dialog").evaluate("e=> e.scrollWidth<=e.clientWidth+1"), language
        assert q("#rel-rows button").first.inner_text() == "Общие данные. Изменение 1"
    store.write("language",{"language":"ru"})
    print("Release localization, protected DWG text and RTL OK")
    assert not problems, problems[:3]


def check_network(page,base,out,store):
    problems=[]
    page.on("pageerror",lambda e:problems.append(str(e)))
    page.on("console",lambda msg:problems.append(msg.text) if msg.type=="error" else None)
    page.set_default_timeout(5000)
    q=page.locator
    def visit(tool,w,h):
        page.set_viewport_size(dict(width=w,height=h))
        page.goto(base+"/utility?host=1&tool="+tool,wait_until="networkidle")
    def snap(name):
        if out:
            page.screenshot(path=out/(name+".png"),animations="disabled")
    for w,h in ((340,665),(974,726)):
        visit("axon",w,h)
        expect(q("#vent-ax-insert")).to_be_enabled()
        expect(q("#vent-ax-source")).to_have_value("example")
        expect(q("#vent-ax-insert")).to_have_text("Вставить пример")
        assert q("#vent-ax-svg path").count()>0
        assert q("#vent-body").evaluate("e=> e.scrollWidth<=e.clientWidth+1"),w
        q("#vent-ax-six").click()
        expect(q("#vent-ax-floors")).to_have_value("6")
        expect(q("#vent-ax-insert")).to_be_enabled()
        if w>720:snap("axon")
        q("#vent-ax-zoom").click()
        expect(q("#vent-ax-detail")).to_be_visible()
        q("#vent-ax-plus").click()
        page.keyboard.press("Escape")
        expect(q("#vent-ax-detail")).to_be_hidden()
        q("#vent-ax-source").select_option("reference")
        expect(q("#vent-ax-insert")).to_be_enabled()
        assert q("#vent-ax-svg path").count()>0
    print("Axon: 340/974, example, six floors, zoom and 9 risers OK")
    for w,h in ((336,640),(1080,768)):
        visit("network",w,h)
        expect(q("#net-list tbody tr")).to_have_count(8)
        expect(q("#net-stats strong").first).to_have_text("360")
        expect(q("#net-insert")).to_be_disabled()
        assert q("#network-root").evaluate("e=>e.scrollWidth<=e.clientWidth+1"), w
        if w>720:snap("network")
        q("#net-map .net-link").first.focus()
        page.keyboard.press("Enter")
        expect(q("#net-edit")).to_be_visible()
        q("#net-custom").select_option("round")
        q("#net-d").fill("200")
        q("#net-zeta").fill("1,2")
        q("#net-editor [type=submit]").click()
        expect(q("#net-list .net-select").first).to_have_text("Ø200")
        q("[data-tab=ends]").click()
        expect(q("#net-list input")).to_have_count(6)
        q("#net-list input").first.fill("240")
        expect(q("#net-stats strong").first).to_have_text("480")
        q("[data-tab=spec]").click()
        expect(q("#net-list tbody")).to_contain_text("Тройник")
        if w>720:snap("network-spec")
    with page.expect_download() as downloaded:
        q("#net-copy").click()
    data=json.loads(downloaded.value.path().read_bytes())
    assert data["format"]=="CadStudio.Network.1" and data["settings"]["zeta"]["N1-N3"]=="1,2",data["settings"]
    page.once("dialog",lambda dialog:dialog.accept())
    q("#net-file").set_input_files({"name":"example.json","mimeType":"application/json","buffer":json.dumps(data).encode()})
    expect(q("#net-source")).to_have_text("Локальная копия")
    expect(q("#net-stats strong").first).to_have_text("480")
    from zipfile import ZipFile
    for button in ("report","spec"):
        with page.expect_download() as downloaded:
            q("#net-"+button).click()
        with ZipFile(downloaded.value.path()) as z:
            assert b't="n"' in z.read("xl/worksheets/sheet1.xml")
    print("Network: 336/1080, keyboard, editing, geometry, JSON, XLSX OK")
    two = {"format":"CadStudio.Network.1", "paths":[[[0,0,0],[1000,0,0]],[[0,1000,0],[1000,1000,0]]],
           "anchors":[], "settings":{"flow":135}}
    q("#net-file").set_input_files({"name":"two.json","mimeType":"application/json","buffer":json.dumps(two).encode()})
    expect(q("#net-component")).to_be_visible()
    q("[data-tab=ends]").click()
    q("#net-list input").first.fill("155")
    expect(q("#net-stats strong").first).to_have_text("155")
    # The old table must not be writable in the same event as a network switch.
    assert q("#net-component").evaluate("""e=>{
        e.value="1";e.dispatchEvent(new Event('input',{bubbles:true}));
        return document.querySelector('#net-list').inert && document.querySelector('#net-form').disabled;
    }""")
    expect(q("#net-stats strong").first).to_have_text("120")
    q("#net-list input").first.fill("173")
    expect(q("#net-stats strong").first).to_have_text("173")
    q("#net-component").select_option("0")
    expect(q("#net-stats strong").first).to_have_text("155")
    q("#net-component").select_option("1")
    expect(q("#net-stats strong").first).to_have_text("173")
    for language in ("en","ar","de"):
        store.write("language",{"language":language})
        for tool in ("network","axon"):
            visit(tool,352,700)
            host = q("#vent-body" if tool=="axon" else "#network-root")
            assert host.evaluate("e=> e.scrollWidth<=e.clientWidth+1"),(language,tool)
            if tool=="network":
                expect(q("#net-list tbody tr")).to_have_count(8)
                expect(q("#net-capture")).not_to_have_text("Считать DWG")
            else:
                expect(q("#vent-ax-insert")).to_be_enabled()
                expect(q("#vent-ax-insert")).not_to_have_text("Вставить пример")
    store.write("language",{"language":"ru"})
    print("Network: isolated edits across two components, English, German and Arabic OK")
    assert not problems, problems[:3]


def check_services(page,base,out,store):
    problems=[]
    page.on("pageerror",lambda e:problems.append(str(e)))
    page.on("console",lambda msg:problems.append(msg.text) if msg.type=="error" else None)
    page.set_default_timeout(6200)
    q=page.locator
    store.write("language",{"language":"ru"})
    def visit(tool,w=1130,h=810):
        page.set_viewport_size(dict(width=w,height=h))
        page.goto(base+"/utility?host=1&tool="+tool,wait_until="networkidle")
        expect(q("#net-list tbody tr")).to_have_count(9)
        assert q("#network-root").evaluate("e=> e.scrollWidth<=e.clientWidth+1"),(w,tool)
        assert q("#net-map .net-link").count()==9
        assert q("#net-form input").evaluate_all("es=>es.every(i=>i.labels.length>0)")
        expect(q("#net-insert")).to_be_disabled()
    def snap(name):
        if out:
            page.screenshot(path=out/(name+".png"),animations="disabled")
    for w,h in ((339,668),(1130,810)):
        visit("water",w,h)
        expect(q("#net-stats strong").first).to_have_text("0,52")
        if w>720:snap("water")
        q("#net-map .net-link").first.focus()
        page.keyboard.press("Enter")
        q("#net-diameter").fill("-2")
        q("#net-editor [type=submit]").click()
        expect(q("#net-edit-error")).not_to_have_text("")
        q("#net-diameter").fill("32")
        q("#net-zeta").fill("1,2")
        q("#net-editor [type=submit]").click()
        expect(q("#net-list .net-select").first).to_have_text("Ø32")
        q("[data-tab=ends]").click()
        q("#net-list .net-select").first.click()
        expect(q("#net-unit-flow")).to_have_value("0.12")
        q("#net-device").select_option("wc")
        q("#net-count").fill("2")
        q("#net-editor [type=submit]").click()
        expect(q("#net-stats strong").first).to_have_text("0,64")
        q("[data-tab=spec]").click()
        expect(q("#net-list")).to_contain_text("Унитаз")
        q("[data-tab=pump]").click()
        expect(q("#net-list tbody tr")).to_have_count(3)
        if w>720:snap("pumps")
        q("#net-list tbody button").first.click()
        expect(q("#net-curve")).to_be_visible()
        assert q("#net-curve svg circle").count()>=3
        if w>720:snap("pump-curve")
        q("#net-curve-close").click()
        q("#net-catalog").click()
        q("#net-curves").fill("Проба;1;20\nПроба;4;15")
        q("#net-editor [type=submit]").click()
        expect(q("#net-list tbody tr")).to_have_count(1)
        expect(q("#net-list tbody")).to_contain_text("Проба")
        with page.expect_download() as downloaded:
            q("#net-copy").click()
        data=json.loads(downloaded.value.path().read_bytes())
        assert data["medium"]=="water" and "Проба" in data["settings"]["catalog"]
        page.once("dialog",lambda dialog:dialog.accept())
        q("#net-file").set_input_files({"name":"water.json","mimeType":"application/json","buffer":json.dumps(data).encode()})
        expect(q("#net-source")).to_have_text("Локальная копия")
        expect(q("#net-stats strong").first).to_have_text("0,64")
        with page.expect_download() as downloaded:
            q("#net-report").click()
        from zipfile import ZipFile
        with ZipFile(downloaded.value.path()) as z:
            assert "Проба" in z.read("xl/worksheets/sheet4.xml").decode()
        q("#net-limit").fill("0")
        expect(q("#net-status")).to_have_class("net-bad")
        expect(q("#net-copy")).to_be_disabled()
        q("#net-reset").click()
        expect(q("#net-copy")).to_be_enabled()
        visit("drain",w,h)
        q("#net-axon").click()
        expect(q("#net-axon")).to_have_attribute("aria-pressed","true")
        if w>720:snap("drain")
        q("#net-expand").click()
        expect(q("#net-large")).to_be_visible()
        assert q("#net-paper text").count()>6
        if w>720:snap("drain-axon")
        q("#net-plus").click()
        expect(q("#net-minus")).to_be_enabled()
        page.keyboard.press("Escape")
        expect(q("#net-large")).to_be_hidden()
        q("#net-mode").select_option("check")
        expect(q("#net-list tbody")).to_contain_text("0")
        q("[data-tab=issues]").click()
        expect(q("#net-list")).to_contain_text("Нет уклона")
        q("#net-mode").select_option("design")
        expect(q("#net-list")).not_to_contain_text("Нет уклона")
        q("#net-originZ").fill("-1,75")
        expect(q("#net-stats strong").nth(1)).to_have_text("-1,75")
        q("#net-mode").select_option("check")
        expect(q("#net-originZ")).to_have_value("0")
        q("#net-mode").select_option("design")
        expect(q("#net-originZ")).to_have_value("-1,75")
        q("#net-slope").fill("0,03")
        expect(q("#net-copy")).to_be_enabled()
        q("[data-tab=segments]").click()
        expect(q("#net-list")).to_contain_text("0,03")
    print("Water/drain: 339 and 1130, keyboard and validation, devices, catalog, slopes, views and files OK")
    for language in ("en","ar","de"):
        store.write("language",{"language":language})
        for tool in ("water","drain"):
            visit(tool,352,700)
            expect(q("#net-capture")).not_to_have_text("Считать DWG")
            expect(q("h1")).not_to_have_text("Водоснабжение" if tool=="water" else "Канализация")
    store.write("language",{"language":"ru"})
    print("Services: English, German and Arabic at 352 OK")
    assert not problems, problems[:3]


def check_heat(page,base,out,store):
    from zipfile import ZipFile
    problems=[]
    page.on("pageerror",lambda e:problems.append(str(e)))
    page.on("console",lambda msg:problems.append(msg.text) if msg.type=="error" else None)
    page.set_default_timeout(6200)
    q=page.locator
    store.write("language",{"language":"ru"})
    def visit(w=1130,h=810):
        page.set_viewport_size(dict(width=w,height=h))
        page.goto(base+"/utility?host=1&tool=heat",wait_until="networkidle")
        expect(q("#net-list tbody tr")).to_have_count(3)
        assert q("#network-root").evaluate("e=> e.scrollWidth<=e.clientWidth+1"),w
        assert q("#net-form input").evaluate_all("es=>es.every(i=>i.labels.length>0)")
        expect(q("#net-insert")).to_be_disabled()
        expect(q("#net-map .heat-rad")).to_have_count(2)
    def snap(name):
        if out:
            page.screenshot(path=out/(name+".png"),animations="disabled")
    for w,h in ((316,649),(1130,810)):
        visit(w,h)
        expect(q("#net-stats strong").first).to_have_text("2,173")
        expect(q("#net-stats strong").nth(2)).to_have_text("18")
        if w>720:snap("heating")
        q("#net-map .heat-side[role=button]").nth(2).focus()
        page.keyboard.press("Enter")
        expect(q("#net-edit-title")).to_contain_text("3")
        assert q("#net-edit").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
        if w>720:snap("heat-wall")
        q("#net-w1-sill").fill("350")
        q("#net-editor [type=submit]").click()
        expect(q("#net-edit")).not_to_be_visible()
        q("[data-tab=issues]").click()
        expect(q("#net-list")).to_contain_text("не помещается")
        expect(q("#net-spec")).to_be_disabled()
        expect(q("#net-report")).to_be_enabled()
        expect(q("#net-map .heat-rad.is-bad")).to_have_count(1)
        q("[data-tab=walls]").click()
        q("#net-list .net-select").nth(2).click()
        q("#net-w2-sill").fill("800")
        q("#net-add-window").click()
        q("#net-editor [type=submit]").click()
        expect(q("#net-edit-error")).to_contain_text("перекрываются")
        q("#net-w3-center").fill("1000")
        q("#net-editor [type=submit]").click()
        expect(q("#net-map .heat-rad")).to_have_count(3)
        expect(q("#net-map .heat-rad.is-bad")).to_have_count(0)
        expect(q("#net-spec")).to_be_enabled()
        q("#net-mode").locator("..").locator("..").locator("summary").click()
        q("#net-thickness").fill("400")
        q("#net-mode").select_option("axes")
        expect(q("#net-spec")).to_be_enabled()
        q("#net-list .net-select").nth(2).click()
        expect(q("#net-openings [id$=-center]").first).to_have_value("800")
        q("#net-discard").click()
        q("#net-mode").select_option("inside")
        expect(q("#net-spec")).to_be_enabled()
        q("#net-mode").locator("..").locator("..").locator("summary").click()
        q("#net-room").select_option("1")
        expect(q("#net-name")).to_have_value("Кабинет")
        q("#net-one").click()
        expect(q("#net-map .heat-rad")).to_have_count(1)
        q("#net-height").fill("0")
        expect(q("#net-status")).to_have_class("net-bad")
        expect(q("#net-copy")).to_be_disabled()
        q("#net-reset").click()
        expect(q("#net-height")).to_have_value("3")
        q("#net-supply").fill("55")
        q("#net-returnT").fill("45")
        expect(q("#net-report")).to_be_enabled()
        assert int(q("#net-stats strong").nth(2).inner_text())>25
        q("[data-tab=losses]").click()
        expect(q(".heat-share")).to_have_count(8)
        if w>720:snap("heat-losses")
        q("[data-tab=flow]").click()
        expect(q("#net-list tbody tr")).to_have_count(2)
        q("[data-tab=radiators]").click()
        expect(q("#net-list tbody tr")).to_have_count(3)
        with page.expect_download() as downloaded:
            q("#net-copy").click()
        data=json.loads(downloaded.value.path().read_bytes())
        assert data["format"]=="CadStudio.Heating.1" and data["settings"]["supply"]=="55"
        assert len(data["settings"]["rooms"][0]["faces"]["2"]["windows"])==2
        page.once("dialog",lambda dialog:dialog.accept())
        q("#net-file").set_input_files({"name":"heat.json","mimeType":"application/json","buffer":json.dumps(data).encode()})
        expect(q("#net-source")).to_have_text("Локальная копия")
        expect(q("#net-map .heat-rad")).to_have_count(3)
        with page.expect_download() as downloaded:
            q("#net-report").click()
        with ZipFile(downloaded.value.path()) as book:
            assert "Кабинет" in book.read("xl/worksheets/sheet4.xml").decode()
            assert len([n for n in book.namelist() if n.startswith("xl/worksheets/")])==6
        q("#net-rectangle").click()
        q("#net-x").fill("0")
        q("#net-new [type=submit]").click()
        expect(q("#net-new-error")).not_to_have_text("")
        q("#net-x").fill("5000")
        q("#net-new [type=submit]").click()
        expect(q("#net-source")).to_have_text("Новая комната")
        expect(q("#net-stats strong").first).to_have_text("0")
        q("#net-list .net-select").first.click()
        q("#net-outer").check()
        expect(q("#net-emit")).to_be_checked()
        q("#net-editor [type=submit]").click()
        expect(q("#net-stats strong").first).to_have_text("0,24")
        expect(q("#net-map .heat-rad")).to_have_count(1)
        print("Heating",w,"rooms, clearances, openings, temperatures, typed XLSX and JSON OK")
    for language in ("en","de","ar"):
        store.write("language",{"language":language})
        visit(352,722)
        expect(q(".net-head h1")).not_to_have_text("Отопление")
    store.write("language",{"language":"ru"})
    print("Heating: English, German and Arabic at 352 OK")
    assert not problems, problems[:3]


def check_model(page,base,out,store):
    problems=[]
    page.on("pageerror",lambda e:problems.append(str(e)))
    page.on("console",lambda msg:problems.append(msg.text) if msg.type=="error" else None)
    page.on("response",lambda r:problems.append((r.status,r.url.split("?")[0])) if r.status>=400 else None)
    page.set_default_timeout(6200)
    q=page.locator
    store.write("language",{"language":"ru"})
    def visit(tool="model",w=1180,h=820):
        page.set_viewport_size(dict(width=w,height=h))
        page.goto(base+"/utility?host=1&tool="+tool,wait_until="networkidle")
        scope="#model-root" if tool=="model" else "#network-root"
        assert q(scope).evaluate("e=> e.scrollWidth<=e.clientWidth+1"),(tool,w)
    def snap(name):
        if out:
            page.screenshot(path=out/(name+".png"),animations="disabled")
    def upload(selector,content):
        q(selector).set_input_files(dict(name="model.json",mimeType="application/json",
                                        buffer=json.dumps(content,ensure_ascii=False).encode()))
    def confirm():
        expect(q("#md-preview")).to_be_visible()
        assert q("#md-preview").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
        assert not page.evaluate("window.networkCanClose()")
        q("#md-preview [data-confirm]").click()
        expect(q("#md-preview")).to_have_count(0)
        expect(q(".md-dialog[open]")).to_have_count(0)
    def download(selector):
        with page.expect_download() as save:
            q(selector).click()
        return save.value.path().read_bytes()
    visit()
    expect(q("#md-try")).to_be_visible()
    q("#md-try").focus()
    page.keyboard.press("Enter")
    confirm()
    expect(q("#md-systems .md-item")).to_have_count(4)
    expect(q("#md-stats strong").first).to_have_text("56,203")
    expect(q("#md-map [data-route]")).to_have_count(26)
    expect(q("#md-map [data-device]")).to_have_count(2)
    expect(q("#md-insert")).to_be_disabled()
    expect(q("#md-list tbody tr")).to_have_count(3)
    snap("model")
    q("#md-list [data-focus='0'] button").click()
    expect(q("#md-map")).to_have_attribute("data-zoom","320")
    expect(q("#md-caption")).to_contain_text("S2")
    snap("model-conflict")
    q("#md-frame").click()
    q("#md-map").focus()
    page.keyboard.press("+")
    expect(q("#md-map")).to_have_attribute("data-zoom","130")
    page.keyboard.press("Home")
    expect(q("#md-map")).to_have_attribute("data-zoom","100")
    q("#md-plan").click()
    expect(q("#md-plan")).to_have_attribute("aria-pressed","true")
    q("#md-tab-conflicts").focus()
    page.keyboard.press("ArrowRight")
    expect(q("#md-tab-rooms")).to_be_focused()
    expect(q("#md-list tbody tr")).to_have_count(2)
    q("#md-list tbody tr").first.locator("button").last.click()
    q("#md-air-use [data-confirm]").click()
    expect(q("#md-preview .md-change").first).to_be_visible()
    snap("model-review")
    confirm()
    expect(q("#md-list tbody tr").first.locator("td").nth(5)).to_have_text("120")
    q("#md-tab-terminals").click()
    q("#md-list tbody tr").first.locator("button").last.click()
    q("#md-assignment select").select_option("S4.R2")
    q("#md-assignment [data-confirm]").click()
    confirm()
    expect(q("#md-list tbody tr").first).to_contain_text("Кабинет")
    q("#md-options").click()
    q("#md-settings input").last.fill("80,5")
    q("#md-settings [data-confirm]").click()
    confirm()
    expect(q("#md-caption")).to_contain_text("80,5")
    q("#md-versions").click()
    q("#md-history [data-confirm]").click()
    confirm()
    expect(q("#md-caption")).to_contain_text("50")
    q("[data-system='S1']").uncheck()
    expect(q("#md-map [data-route]")).to_have_count(18)
    expect(q("#md-stats strong").first).to_have_text("56,203")
    q("#md-all").click()
    q("[data-edit-system='S2']").click()
    expect(q("#md-system-editor")).to_be_visible()
    assert q("#md-system-editor input").evaluate_all("es=>es.every(i=>i.labels.length)")
    shift=q("#md-system-editor input").last
    before=shift.input_value()
    shift.fill("450")
    expect(q("#md-remove")).to_be_disabled()
    expect(q("#md-system-editor [role=status]")).to_be_visible()
    shift.fill(before)
    expect(q("#md-remove")).to_be_enabled()
    shift.fill("450")
    q("#md-system-editor [data-confirm]").click()
    confirm()
    q("#md-ap").click()
    q("#md-exchange select").select_option("sheets")
    expect(q("#md-exchange li")).to_have_count(2)
    q("#md-exchange input").check()
    snap("model-cadbereit")
    ap=download("#md-exchange [data-confirm]").decode()
    assert "param CS_L13" in ap and "sheet(" in ap and 'mark="P3.1"' in ap
    assert download("#md-excel").startswith(b"PK")
    back=json.loads(download("#md-json"))
    assert back["format"]=="CadStudio.Model.1" and back["items"][1]["shift"][2]==450
    q("[data-edit-system='S4']").click()
    q("#md-remove").click()
    expect(q("#md-preview .md-risk").first).to_be_visible()
    confirm()
    expect(q("#md-systems .md-item")).to_have_count(3)
    print("Combined model, zoom, flow transfer, assignment, shift, history, removal, AP, JSON and Excel OK")
    page.set_viewport_size(dict(width=321,height=704))
    upload("#md-file",back)
    confirm()
    expect(q("#md-stats strong").first).to_have_text("56,203")
    expect(q("#md-systems")).not_to_be_visible()
    page.evaluate("document.getElementById('model-root').scrollTop=0")
    snap("model-small")
    q("#md-toggle").click()
    expect(q("#md-systems")).to_be_visible()
    q("[data-edit-system='S1']").click()
    expect(q("#md-system-editor")).to_be_visible()
    assert q("#md-system-editor").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    page.keyboard.press("Escape")
    q("#md-toggle").click()
    q("#md-tab-routes").click()
    q("#md-list tbody tr").first.locator("button").click()
    expect(q("#md-map")).to_have_attribute("data-zoom","200")
    assert q("#model-root").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    report={"services":{"routes":{"d1":{"system":"П5","kind":"duct","width":150,"height":150,
             "round":True,"flow_m3h":320,"points":[[0,0,3200],[3000,0,3200]]}}}}
    upload("#md-file",report)
    q("#md-report [data-confirm]").click()
    confirm()
    expect(q("#md-stats strong").first).to_have_text("3")
    for language,width in (("en",318),("de",1100),("ar",340),("ru",1120)):
        store.write("language",{"language":language})
        visit("model",width,730)
        expect(q("#md-stats strong").first).to_be_visible()
        expect(q("#md-map [data-route]")).to_have_count(1)
        if language!="ru":
            assert q("#model-root h1").inner_text()!="Инженерная модель"
        q("#md-options").click()
        assert q("#md-settings").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
        q("#md-settings [data-dismiss]").click()
    print("Combined model narrow layout, recovery, CADBereit report and RTL switching OK")
    for tool in ("network","water","drain","heat"):
        visit(tool,1130,810)
        expect(q("#net-model-add")).to_be_enabled()
        q("#net-model-add").click()
        expect(q("#md-add")).to_be_visible()
        q("#md-add select").first.select_option("")
        q("#md-add input").first.fill("Проверка "+tool)
        q("#md-add [data-confirm]").click()
        confirm()
        expect(q("#net-model-show")).to_be_visible()
        if tool=="water":
            q("#net-tag").fill("Тест 7")
            expect(q("#net-model-add")).to_be_enabled()
            q("#net-drafts").click()
            expect(q("#md-drafts select :checked")).to_contain_text("Тест 7")
            q("#md-drafts [data-dismiss]").click()
            visit(tool,320,720)
            q("#net-drafts").click()
            q("#md-drafts [data-confirm]").click()
            expect(q("#net-tag")).to_have_value("Тест 7")
            expect(q("#net-insert")).to_be_disabled()
    assert not problems,problems[:4]
    print("Four discipline handoffs, independent recovery after window closes and valid downloads OK")


def check_languages(page,base,out,store):
    """Scan real sample content, including protected fields, SVG labels and numeric units."""
    import languages
    import re
    problems=[]
    page.on("pageerror",lambda e:problems.append(str(e)))
    q=page.locator
    page.set_default_timeout(7000)
    def visit(tool,code):
        store.write("language",{"language":code})
        page.goto(base+"/utility?host=1&tool="+tool,wait_until="networkidle")
        expect(q("html")).to_have_attribute("lang",code)
    def check_sample(selector,code):
        region=q(selector)
        # innerText of a select includes old, user-named projects. Check the active sample.
        values=region.evaluate("""root=>{
          const texts=[], walk=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
          while(walk.nextNode()){
            const node=walk.currentNode,el=node.parentElement;
            if(!el.closest("select,script,style")&&el.getClientRects().length)texts.push(node.data);
          }
          for(const el of root.querySelectorAll("input,select")){
            if(el.getClientRects().length && el.type!=="hidden")
               texts.push(el.tagName==="SELECT"?el.selectedOptions[0]?.textContent:el.value);
          }
          return texts;
        }""")
        missed=[line for value in values for line in (value or "").splitlines() if re.search("[А-Яа-яЁё]",line)]
        assert not missed,(code,selector,missed[:3])
    def download_system():
        expect(q("#net-copy")).to_be_enabled()
        with page.expect_download() as downloaded:
            q("#net-copy").click()
        return json.loads(downloaded.value.path().read_bytes())["settings"]["system"]
    page.set_viewport_size(dict(width=1250,height=865))
    for code in languages.COLUMNS:
        visit("model",code)
        # A previous model can exist in the fixture. Always create a new sample.
        q("#md-example:visible, #md-try:visible").first.click()
        expect(q("#md-preview")).to_be_visible()
        check_sample("#md-preview",code)
        q("#md-preview [data-confirm]").click()
        expect(q("#md-preview")).to_have_count(0)
        expect(q("#md-list tbody tr")).to_have_count(3)
        expect(q("#md-project option:checked")).to_contain_text(languages.messages(code)["Учебный корпус"])
        expect(q("html")).to_have_attribute("dir","rtl" if code in ("ar","ur") else "ltr")
        assert q("#md-list bdi").first.evaluate("e=>getComputedStyle(e).direction==='ltr'")
        check_sample("#model-root",code)
        for tab in ("rooms","terminals","routes","materials","issues"):
            q("#md-tab-"+tab).click()
            check_sample("#md-list",code)
        if code in ("ar","ur"):
            visit("drain",code)
            q("#net-axon").click()
            q("#net-expand").click()
            elevation=q("#net-paper text").filter(has_text="+3.194")
            expect(elevation).to_be_visible()
            # Logical text order alone cannot detect a sign drawn after the number.
            assert elevation.evaluate(r"""el=>{
              const i=el.textContent.replace(/\s+/g," ").indexOf("+");
              return el.getStartPositionOfChar(i).x<el.getStartPositionOfChar(i+1).x;
            }"""),code
    visit("network","en")
    expect(q("#net-system")).to_have_value("V1")
    store.write("language",{"language":"ru"})
    page.evaluate("window.dispatchEvent(new Event('focus'))")
    expect(q("#net-system")).to_have_value("В1")
    q("#net-flow").fill("130")
    assert download_system()=="В1"
    q("#net-system").fill("V1")
    store.write("language",{"language":"de"})
    page.evaluate("window.dispatchEvent(new Event('focus'))")
    expect(q("html")).to_have_attribute("lang","de")
    assert download_system()=="V1"
    visit("water","en")
    q("[data-tab=ends]").click()
    q("#net-list .net-select").first.click()
    q("#net-device").select_option("custom")
    q("#net-device-name").fill("В1")
    q("#net-editor [type=submit]").click()
    expect(q("#net-list .net-select").first).to_have_text("В1")
    expect(q("#net-list .net-select").first).to_have_attribute("aria-label",re.compile("В1$"))
    expect(q("#net-map [aria-label$='В1']")).to_have_count(1)
    q("[data-tab=spec]").click()
    expect(q("#net-list")).to_contain_text("В1")
    assert not problems,problems[:3]
    store.write("language",{"language":"ru"})
    print("All localized models, coordinate order, language changes and user names OK")


def check_nano(page,base,out,store):
    problems=[]
    page.on("response",lambda r:problems.append((r.status,r.url.split("?")[0])) if r.status>=400 else None)
    page.on("pageerror",lambda e:problems.append(str(e)))
    page.on("console",lambda msg:problems.append(msg.text) if msg.type=="error" else None)
    page.set_default_timeout(5800)
    q=page.locator
    def visit(path,w,h):
        page.set_viewport_size(dict(width=w,height=h))
        page.goto(base+path,wait_until="networkidle")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),(path,w)
    for w,h in ((318,698),(1130,810)):
        visit("/?compact=1",w,h)
        expect(q("[data-key='CSTSHEETPDF']")).to_have_count(0)
        expect(q("#compact-groups [data-key='duct:heat']")).to_have_count(1)
        expect(q("#compact-groups [data-key='duct:model']")).to_have_count(1)
        expect(q("[data-cancel-cad]:visible")).to_have_count(0)
        visit("/utility?tool=water&host=1",w,h)
        pick=q(".nano-pick button").first
        expect(pick).to_be_visible()
        pick.focus()
        page.keyboard.press("Space")
        expect(q(".nano-clear")).to_be_visible()
        q("#net-capture").click()
        expect(q("#net-insert")).to_be_enabled()
        if out and w>600:
            page.screenshot(path=out/"nano-water.png",animations="disabled")
        if w>600:
            q("#net-model-add").click()
            q("#md-add [data-confirm]").click()
            q("#md-preview [data-confirm]").click()
            expect(q("#net-model-show")).to_be_visible()
        pick.click()
        expect(q("#net-insert")).to_be_disabled()
        expect(q("#net-model-add")).to_be_disabled()
        expect(q(".nano-note")).to_contain_text("Считать")
        expect(q("#net-copy")).to_be_enabled()
        q("#net-capture").click()
        expect(q("#net-insert")).to_be_enabled()
        q(".nano-clear").click()
        expect(q("#net-insert")).to_be_disabled()
        expect(pick).to_be_focused()
        for tool in ("room","axon","route","node","network","drain","heat"):
            visit("/utility?tool="+tool+"&host=1",w,h)
            if tool=="node":
                expect(q("#vent-sources button[data-src=file]")).to_be_hidden()
            elif tool=="route":
                expect(q("#vent-start")).to_be_hidden()
            else:
                expect(q(".nano-pick").first).to_be_visible()
        print("nanoCAD",w,"catalog, pick, reselection, release and tool layout OK")
    assert not problems,problems[:3]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--only",choices=["main","network","services","heat","model","languages","nano"])
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, server.LocalApp(("127.0.0.1",0),DemoHandler) as http:
        test = fixture(http,Path(tmp))
        worker = threading.Thread(target=http.serve_forever,args=(.05,),daemon=True)
        worker.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(channel="msedge",headless=True)
                try:
                    page=browser.new_context().new_page()
                    if args.only in (None,"main"):
                        check(page,http.app.origin,args.out,http.app.storage)
                    if args.only in (None,"network"):
                        check_network(page,http.app.origin,args.out,http.app.storage)
                    if args.only in (None,"services"):
                        check_services(page,http.app.origin,args.out,http.app.storage)
                    if args.only in (None,"heat"):
                        check_heat(page,http.app.origin,args.out,http.app.storage)
                    if args.only in (None,"model"):
                        check_model(page,http.app.origin,args.out,http.app.storage)
                    if args.only in (None,"languages"):
                        check_languages(page,http.app.origin,args.out,http.app.storage)
                    if args.only in (None,"nano"):
                        nano_fixture(test)
                        check_nano(page,http.app.origin,args.out,http.app.storage)
                finally:
                    browser.close()
        finally:
            http.shutdown()
            worker.join(2)
            test.doCleanups()


if __name__=="__main__":
    main()
