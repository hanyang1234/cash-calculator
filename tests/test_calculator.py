"""Browser tests for the cash calculator. See README.md for how to run them."""

import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

ROOT = Path(__file__).resolve().parent.parent
DENOMINATIONS = [1, 2, 5, 10, 20, 50, 100]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


@pytest.fixture(scope="session")
def site_url():
    """Serve the real page on a free local port."""
    handler = partial(QuietHandler, directory=str(ROOT))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        yield f"http://127.0.0.1:{server.server_port}/"
        server.shutdown()
        thread.join()


@pytest.fixture
def calculator(page: Page, site_url: str):
    """Open the page, and fail the test if the page has a script error."""
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(site_url)
    yield page
    assert errors == []


def field(page: Page, denomination: int):
    return page.get_by_role(
        "textbox", name=f"Number of ${denomination} bills", exact=True
    )


def row(page: Page, denomination: int):
    return page.locator(".row").filter(has=page.locator(f"#bill-{denomination}"))


def expect_total(page: Page, total: str, summary: str):
    expect(page.locator("#total")).to_have_text(total)
    expect(page.locator("#summary")).to_have_text(summary)


def test_starts_at_zero_with_every_denomination(calculator: Page):
    expect(calculator.locator(".bill")).to_have_text(
        ["$1", "$2", "$5", "$10", "$20", "$50", "$100"]
    )
    for denomination in DENOMINATIONS:
        expect(field(calculator, denomination)).to_have_value("")
    expect_total(calculator, "$0", "0 bills")


@pytest.mark.parametrize("denomination", DENOMINATIONS)
def test_each_denomination(calculator: Page, denomination: int):
    field(calculator, denomination).fill("3")

    expect(row(calculator, denomination).locator(".subtotal")).to_have_text(
        f"${denomination * 3}"
    )
    expect_total(calculator, f"${denomination * 3}", "3 bills")


def test_updates_after_each_key(calculator: Page):
    twenty = field(calculator, 20)

    twenty.press("1")
    expect_total(calculator, "$20", "1 bill")
    twenty.press("2")
    expect_total(calculator, "$240", "12 bills")
    twenty.press("Backspace")
    expect_total(calculator, "$20", "1 bill")
    twenty.press("Backspace")
    expect_total(calculator, "$0", "0 bills")


def test_adds_mixed_bills(calculator: Page):
    for count, denomination in enumerate(DENOMINATIONS, start=1):
        field(calculator, denomination).fill(str(count))

    expect(calculator.locator(".subtotal")).to_have_text(
        ["$1", "$4", "$15", "$40", "$100", "$300", "$700"]
    )
    expect_total(calculator, "$1,160", "28 bills")


def test_largest_allowed_total(calculator: Page):
    for denomination in DENOMINATIONS:
        field(calculator, denomination).fill("1000000")

    expect_total(calculator, "$188,000,000", "7,000,000 bills")


@pytest.mark.parametrize(
    ("entry", "total", "summary"),
    [
        ("", "$0", "0 bills"),
        ("0", "$0", "0 bills"),
        ("007", "$35", "7 bills"),
        (" 12 ", "$60", "12 bills"),
        ("1,250", "$6,250", "1,250 bills"),
        ("1,000,000", "$5,000,000", "1,000,000 bills"),
    ],
)
def test_accepts_valid_entries(
    calculator: Page, entry: str, total: str, summary: str
):
    five = field(calculator, 5)
    five.fill(entry)

    expect(five).to_have_attribute("aria-invalid", "false")
    expect_total(calculator, total, summary)


@pytest.mark.parametrize(
    "entry", ["-5", "1.5", "abc", "1e3", "1,5", "1 000", "1000001"]
)
def test_rejects_invalid_entry_until_fixed(calculator: Page, entry: str):
    field(calculator, 10).fill("2")
    five = field(calculator, 5)
    error = row(calculator, 5).locator(".error")

    five.fill(entry)
    expect(five).to_have_attribute("aria-invalid", "true")
    expect(five).to_have_accessible_description(
        "Enter a whole number from 0 to 1,000,000."
    )
    expect(error).to_be_visible()
    expect(row(calculator, 5).locator(".subtotal")).to_have_text("—")
    expect(row(calculator, 10).locator(".subtotal")).to_have_text("$20")
    expect_total(calculator, "—", "Fix the marked entry to see the total")

    five.fill("1")
    expect(five).to_have_attribute("aria-invalid", "false")
    expect(error).to_be_hidden()
    expect_total(calculator, "$25", "3 bills")


def test_total_stays_hidden_until_every_error_is_fixed(calculator: Page):
    field(calculator, 1).fill("x")
    field(calculator, 100).fill("y")

    field(calculator, 1).fill("1")
    expect_total(calculator, "—", "Fix the marked entry to see the total")

    field(calculator, 100).fill("1")
    expect_total(calculator, "$101", "2 bills")


def test_enter_moves_through_fields_and_stops_at_the_last(
    calculator: Page, site_url: str
):
    field(calculator, 1).focus()
    for denomination in DENOMINATIONS:
        current = field(calculator, denomination)
        expect(current).to_be_focused()
        current.press("1")
        current.press("Enter")

    expect(field(calculator, 100)).to_be_focused()
    expect(calculator).to_have_url(site_url)
    expect_total(calculator, "$188", "7 bills")


def test_enter_selects_the_next_entry_so_typing_replaces_it(calculator: Page):
    field(calculator, 2).fill("45")

    field(calculator, 1).press("Enter")
    calculator.keyboard.type("6")

    expect(field(calculator, 2)).to_have_value("6")
    expect_total(calculator, "$12", "6 bills")


def test_clear_all_resets_entries_and_errors(calculator: Page):
    field(calculator, 20).fill("4")
    field(calculator, 50).fill("1.5")

    calculator.get_by_role("button", name="Clear all").click()

    for denomination in DENOMINATIONS:
        expect(field(calculator, denomination)).to_have_value("")
        expect(field(calculator, denomination)).to_have_attribute(
            "aria-invalid", "false"
        )
        expect(row(calculator, denomination).locator(".error")).to_be_hidden()
        expect(row(calculator, denomination).locator(".subtotal")).to_have_text("$0")
    expect(field(calculator, 1)).to_be_focused()
    expect_total(calculator, "$0", "0 bills")


def test_recalculates_entries_restored_by_the_browser(calculator: Page):
    # Browsers differ in when they restore entries, so simulate it: set a value
    # without an input event, then send the event the page listens for.
    field(calculator, 20).evaluate("element => { element.value = '3'; }")
    expect_total(calculator, "$0", "0 bills")

    calculator.evaluate("window.dispatchEvent(new Event('pageshow'))")

    expect_total(calculator, "$60", "3 bills")


def test_works_without_any_other_requests(page: Page, site_url: str):
    requests = []
    page.on("request", lambda request: requests.append(request.url))

    page.goto(site_url)
    field(page, 100).fill("2")
    expect_total(page, "$200", "2 bills")

    # The icon is built into the page as a data: URL, so it needs no server.
    assert [url for url in requests if not url.startswith("data:")] == [site_url]


@pytest.mark.parametrize("color_scheme", ["light", "dark"])
@pytest.mark.parametrize("width", [320, 1280])
def test_large_values_and_errors_fit_the_screen(
    calculator: Page, width: int, color_scheme: str
):
    calculator.set_viewport_size({"width": width, "height": 740})
    calculator.emulate_media(color_scheme=color_scheme)

    def assert_no_sideways_scrolling():
        assert calculator.evaluate(
            "document.documentElement.scrollWidth"
            " <= document.documentElement.clientWidth"
        )

    for denomination in DENOMINATIONS:
        field(calculator, denomination).fill("1000000")
    expect_total(calculator, "$188,000,000", "7,000,000 bills")
    assert_no_sideways_scrolling()

    field(calculator, 5).fill("1.5")
    expect(row(calculator, 5).locator(".error")).to_be_visible()
    assert_no_sideways_scrolling()


# Short enough that the total can reach the top of the screen when scrolling.
SCREENS = [(1280, 500), (375, 500), (320, 330), (667, 330)]


def expect_total_at_top(page: Page):
    page.wait_for_function(
        "Math.abs(document.querySelector('.total').getBoundingClientRect().top) < 1"
    )
    expect(page.locator("#total")).to_be_in_viewport(ratio=1)


@pytest.mark.parametrize(("width", "height"), SCREENS)
def test_total_stays_at_the_top_when_scrolling(
    calculator: Page, width: int, height: int
):
    calculator.set_viewport_size({"width": width, "height": height})
    calculator.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    assert calculator.evaluate("window.scrollY") > 0
    expect_total_at_top(calculator)

    hundred = field(calculator, 100)
    hundred.fill("3")

    expect_total(calculator, "$300", "3 bills")
    expect_total_at_top(calculator)


@pytest.mark.parametrize(("width", "height"), SCREENS)
def test_total_does_not_cover_the_current_field(
    calculator: Page, width: int, height: int
):
    calculator.set_viewport_size({"width": width, "height": height})

    def expect_field_below_total(denomination: int):
        current = field(calculator, denomination)
        expect(current).to_be_focused()
        expect(current).to_be_in_viewport(ratio=1)
        calculator.wait_for_function(
            "document.activeElement.getBoundingClientRect().top"
            " >= document.querySelector('.total').getBoundingClientRect().bottom"
        )

    field(calculator, 1).focus()
    for denomination in DENOMINATIONS:
        expect_field_below_total(denomination)
        calculator.keyboard.press("Enter")

    for denomination in reversed(DENOMINATIONS):
        expect_field_below_total(denomination)
        calculator.keyboard.press("Shift+Tab")


def test_total_follows_the_visible_area_when_a_phone_keyboard_moves_it(
    page: Page, site_url: str
):
    # Playwright can't open a phone keyboard, so use a stand-in for the browser's
    # visualViewport, which reports the part of the page that is visible.
    page.add_init_script(
        """
        const fake = Object.assign(new EventTarget(), {
          offsetTop: 0, height: 667, scale: 1,
        });
        Object.defineProperty(window, "visualViewport", { value: fake });
        window.moveVisibleArea = (changes, type) => {
          Object.assign(fake, changes);
          fake.dispatchEvent(new Event(type));
          return document.querySelector(".total").getBoundingClientRect().top;
        };
        """
    )
    page.set_viewport_size({"width": 375, "height": 667})
    page.goto(site_url)
    start = page.evaluate(
        "document.querySelector('.total').getBoundingClientRect().top"
    )

    def move(changes, event="scroll"):
        return page.evaluate(
            "([changes, event]) => moveVisibleArea(changes, event)", [changes, event]
        )

    # Moves with the visible area, without drifting when events repeat.
    assert move({"offsetTop": 250, "height": 330}, "resize") == pytest.approx(250, abs=1)
    assert move({"offsetTop": 250}) == pytest.approx(250, abs=1)
    assert move({"offsetTop": 180}) == pytest.approx(180, abs=1)

    # Stays in place when the page scrolls as well.
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_function(
        "Math.abs(document.querySelector('.total').getBoundingClientRect().top - 180) < 1"
    )
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_function("window.scrollY === 0")

    # Returns to its usual place when zoomed in or when the keyboard closes.
    assert move({"scale": 2}, "resize") == pytest.approx(start, abs=1)
    assert move({"scale": 1}, "resize") == pytest.approx(180, abs=1)
    assert move({"offsetTop": 0, "height": 667}, "resize") == pytest.approx(start, abs=1)
