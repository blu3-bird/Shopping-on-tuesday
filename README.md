<!-- TOP BANNER -->
<div align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:ff00c8,100:00c6ff&height=160&text=Shopping-on-Tuesday&fontSize=48&fontColor=ffffff&animation=twinkling"/>
</div>


<p align="center">
  <img src="https://img.shields.io/badge/-Python-blue?logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/License-MIT-green" />
  <img src="https://img.shields.io/badge/Flask-App-orange?logo=flask&logoColor=white" />
  <img src="https://img.shields.io/github/stars/blu3-bird/Shopping-on-tuesday?style=flat&color=blue" />
  <img src="https://img.shields.io/github/forks/blu3-bird/Shopping-on-tuesday?style=flat&label=Forks" />
  <img src="https://img.shields.io/github/contributors/blu3-bird/Shopping-on-tuesday?style=flat&label=Contributors" />
  <img src="https://img.shields.io/github/last-commit/blu3-bird/Shopping-on-tuesday?style=flat" />
</p>


## 📝 Description

Shopping-on-Tuesday is a clean and beginner-friendly e-commerce platform built for Instagram-based stationery shops.  
Powered by **Flask + SQLAlchemy**, it delivers a smooth workflow — from browsing products to signing in — without unnecessary overhead.

If you want something minimal but functional, this project is the sweet spot.

---

## 🛠️ Tech Stack

- 🐍 Python  
- 🔥 Flask  
- 🗄️ SQLAlchemy  
- 🎨 Jinja2  
- 🌐 HTML / CSS / JavaScript  

---

## 📁 Project Structure

```
Shopping-on-tuesday/
├── .all-contributorsrc
├── config.py
├── CONTRIBUTORS.md
├── LICENSE
├── README.md
├── requirements.txt
├── run.py
└── app/
    ├── constants.py
    ├── models.py
    ├── __init__.py
    ├── templates/
    │   ├── base.html
    │   ├── main/
    │   │   ├── index.html
    │   │   ├── products.html
    │   │   └── product_detail.html
    │   ├── errors/
    │   │   ├── 400.html
    │   │   └── 500.html
    │   ├── components/
    │   │   └── trust_badges.html
    │   ├── auth/
    │   │   └── login.html
    │   └── admin/
    │       ├── add_product.html
    │       ├── dashboard.html
    │       ├── edit_product.html
    │       └── product_list.html
    ├── main/
    │   ├── routes.py
    │   └── __init__.py
    ├── auth/
    │   ├── forms.py
    │   ├── routes.py
    │   └── __init__.py
    ├── admin/
    │   ├── forms.py
    │   ├── routes.py
    │   └── __init__.py
    └── static/
        ├── js/
        │   └── main.js
        ├── fonts/
        │   └── anton-latin.woff2
        └── css/
            ├── error.css
            ├── add_edit_product.css
            ├── admin.css
            ├── base.css
            ├── cart.css
            ├── index.css
            ├── products.css
            ├── product_detail.css
            └── super_admin_login.css
```

## 👥 Contributing

Contributions are welcome! Here's how you can help:

## Installation and launch:

1. **Install** Python (v3.8+ recommended)
2. **Fork** the repository
3. **Clone** your fork: `git clone https://github.com/your-name/Shopping-on-tuesday.git`
4. **Create** a virtual environment: `python -m venv venv`
5. **Activate** the virtual environment: `venv\Scripts\activate`
6. **Install** dependencies: `pip install -r requirements.txt`
7. **Start** PostgreSQL with Docker (see [Local PostgreSQL](#-local-postgresql-with-docker))
8. **Create** the database tables: `poetry run flask --app run.py db upgrade`
9. **Launch** the project: `python run.py`

## 🐘 Local PostgreSQL with Docker

The app uses PostgreSQL, not SQLite. Start a free local container on port 5433:

```bash
docker run -d --name shopping-postgres --restart unless-stopped \
  -e POSTGRES_USER=shopping -e POSTGRES_PASSWORD=shopping \
  -e POSTGRES_DB=shopping_on_tuesday -p 5433:5432 postgres:16-alpine
```

Set `DATABASE_URL` in `.env`:

```
DATABASE_URL=postgresql+psycopg2://shopping:shopping@127.0.0.1:5433/shopping_on_tuesday
```

Then run `poetry run flask --app run.py db upgrade` to create or update the tables. To use Neon or Supabase instead, put that URL in `DATABASE_URL`. Keep the `sslmode=require` part for Neon.

## 🧪 Tests

Run the test suite with:

```bash
poetry install --with dev
poetry run pytest
```

The tests use a PostgreSQL test database and the `testing` config. Create it once in the Docker container:

```bash
docker exec shopping-postgres createdb -U shopping shopping_on_tuesday_test
```

The test database name must end with `_test`, because each test drops its tables. Set `TEST_DATABASE_URL` to use another Postgres database. The tests cover the public pages, the cart and checkout flow, admin login, the price filter, and the Tuesday Drop design rules. GitHub Actions starts the same Postgres container for every pull request to `main` (`.github/workflows/tests.yml`).

## 🧩 Meesho batch clip Chrome extension

The free extension lives in `extension/meesho-batch-clipper`. It sends every product on a Meesho search or category page to `/admin/meesho/clip` in one click.

1. Open `chrome://extensions` and turn on **Developer mode**.
2. Click **Load unpacked** and pick `extension/meesho-batch-clipper`.
3. Log in to your store as admin, open a Meesho search or category page, click the extension icon, and click **Clip this page**.
4. Confirm the products on the clip preview page, then post them from `/admin/meesho`.

See `extension/meesho-batch-clipper/README.md` for details and limits.

## How to make changes:

9. **Create** a new branch: `git checkout -b feature/your-feature`
10. **Make** your changes to the code
11. **Commit** your changes: `git commit -am 'Add some feature'`
12. **Push** to your branch: `git push origin feature/your-feature`
13. **Open** a pull request

Please ensure your code follows the project's style guidelines and includes tests where applicable.

## 🌟 Contributors



<!-- ALL-CONTRIBUTORS-LIST:START -->
<!-- prettier-ignore-start -->
<!-- markdownlint-disable -->
<table>
  <tbody>
    <tr>
      <td align="center" valign="top" width="14.28%"><a href="https://github.com/blu3-bird"><img src="https://avatars.githubusercontent.com/u/194448323?v=4?s=100" width="100px;" alt="Pardeep Singh"/><br /><sub><b>Pardeep Singh</b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=blu3-bird" title="Code">💻</a></td>
      <td align="center" valign="top" width="14.28%"><a href="https://github.com/ZainabTravadi"><img src="https://avatars.githubusercontent.com/u/195310178?v=4?s=100" width="100px;" alt="Zainab Travadi"/><br /><sub><b>Zainab Travadi</b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=ZainabTravadi" title="Code">💻</a></td>
      <td align="center" valign="top" width="14.28%"><a href="https://github.com/etaiami09-cmd"><img src="https://avatars.githubusercontent.com/u/235846178?v=4?s=100" width="100px;" alt="Etai codes"/><br /><sub><b>Etai codes</b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=etaiami09-cmd" title="Code">💻</a></td>
      <td align="center" valign="top" width="14.28%"><a href="https://github.com/MeloveGupta"><img src="https://avatars.githubusercontent.com/u/119809561?v=4?s=100" width="100px;" alt="Melove Gupta"/><br /><sub><b>Melove Gupta</b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=MeloveGupta" title="Code">💻</a></td>
      <td align="center" valign="top" width="14.28%"><a href="https://github.com/rooqidev"><img src="https://avatars.githubusercontent.com/u/227508742?v=4?s=100" width="100px;" alt="Rooqidev"/><br /><sub><b>Rooqidev</b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=rooqidev" title="Code">💻</a></td>
      <td align="center" valign="top" width="14.28%"><a href="https://github.com/Padhmashikha"><img src="https://avatars.githubusercontent.com/u/219302428?v=4?s=100" width="100px;" alt="Padhmashikha Iyapparaju"/><br /><sub><b>Padhmashikha Iyapparaju</b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=Padhmashikha" title="Code">💻</a></td>
      <td align="center" valign="top" width="14.28%"><a href="https://github.com/MVGRAO"><img src="https://avatars.githubusercontent.com/u/134282307?v=4?s=100" width="100px;" alt="Venkata Gajapathi Rao Mugunda"/><br /><sub><b>Venkata Gajapathi Rao Mugunda</b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=MVGRAO" title="Code">💻</a></td>
    </tr>
    <tr>
      <td align="center" valign="top" width="14.28%"><a href="https://github.com/leotrevizo37"><img src="https://avatars.githubusercontent.com/u/63759139?v=4?s=100" width="100px;" alt="Leo Trevizo"/><br /><sub><b>Leo Trevizo</b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=leotrevizo37" title="Code">💻</a></td>
      <td align="center" valign="top" width="14.28%"><a href="https://github.com/MalathiBalaraman31"><img src="https://avatars.githubusercontent.com/u/149077958?v=4?s=100" width="100px;" alt="Malathi "/><br /><sub><b>Malathi </b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=MalathiBalaraman31" title="Code">💻</a></td>
      <td align="center" valign="top" width="14.28%"><a href="https://anujcom.vercel.app/"><img src="https://avatars.githubusercontent.com/u/154220750?v=4?s=100" width="100px;" alt="Anuj Kumar"/><br /><sub><b>Anuj Kumar</b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=Anujpandey12345" title="Code">💻</a></td>
      <td align="center" valign="top" width="14.28%"><a href="https://github.com/matthiastz"><img src="https://avatars.githubusercontent.com/u/23010759?v=4?s=100" width="100px;" alt="Matthias Tietz"/><br /><sub><b>Matthias Tietz</b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=matthiastz" title="Code">💻</a></td>
      <td align="center" valign="top" width="14.28%"><a href="https://xlebovoz-links.vercel.app/"><img src="https://avatars.githubusercontent.com/u/189365255?v=4?s=100" width="100px;" alt="XLEB"/><br /><sub><b>XLEB</b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=xlebovoz" title="Documentation">📖</a> <a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=xlebovoz" title="Code">💻</a> <a href="#design-xlebovoz" title="Design">🎨</a></td>
      <td align="center" valign="top" width="14.28%"><a href="https://github.com/archirajpoot"><img src="https://avatars.githubusercontent.com/u/229604202?v=4?s=100" width="100px;" alt="Archi Singh Rajput"/><br /><sub><b>Archi Singh Rajput</b></sub></a><br /><a href="#design-archirajpoot" title="Design">🎨</a></td>
      <td align="center" valign="top" width="14.28%"><a href="https://github.com/Sachin004-tech"><img src="https://avatars.githubusercontent.com/u/174443010?v=4?s=100" width="100px;" alt="Sachin"/><br /><sub><b>Sachin</b></sub></a><br /><a href="https://github.com/blu3-bird/Shopping-on-tuesday/commits?author=Sachin004-tech" title="Code">💻</a> <a href="#design-Sachin004-tech" title="Design">🎨</a></td>
    </tr>
  </tbody>
</table>

<!-- markdownlint-restore -->
<!-- prettier-ignore-end -->

<!-- ALL-CONTRIBUTORS-LIST:END -->

---

## 📜 License

This project is licensed under the **MIT License**.

---

<!-- BOTTOM BANNER -->
<div align="center">
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:ff00c8,100:00c6ff&height=160&section=footer&fontSize=0&animation=twinkling"/>
</div>


