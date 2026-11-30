# Cash Counter

A static web page that totals US bills ($1, $2, $5, $10, $20, $50 and $100) as you enter how many you have.

Everything runs in the browser. There is no backend, build step or dependency, and your entries are not sent anywhere. To use it locally, open `index.html`.

## Publish with GitHub Pages

1. Put `index.html` at the top level of a GitHub repository, on the `main` branch.
2. In the repository, go to **Settings → Pages**.
3. Under **Build and deployment**, set **Source** to **Deploy from a branch**.
4. Choose the `main` branch and the `/ (root)` folder, then select **Save**.

After GitHub finishes publishing, the Pages settings show the site's address. For a project repository, it is usually `https://<username>.github.io/<repository>/`.

## Run the tests

The tests open the real page in Chromium, Firefox and WebKit (the browser engine behind Safari) using [Playwright](https://playwright.dev/python/). GitHub Actions runs them on every push and pull request. Results are in the repository's **Actions** tab. With the Pages setup above, a failed test does not stop the site from updating.

To run them on your own computer, you need Python 3.12. These macOS and Linux commands keep the test tools outside the project folder, so OneDrive does not sync them. Run them from the project folder:

```bash
python3.12 -m venv ~/.venvs/cash-calculator
~/.venvs/cash-calculator/bin/python -m pip install -r requirements-dev.txt
~/.venvs/cash-calculator/bin/python -m playwright install chromium firefox webkit
~/.venvs/cash-calculator/bin/python -m pytest tests --browser chromium --browser firefox --browser webkit
```

After the first time, you only need the last command, unless `requirements-dev.txt` changes.
