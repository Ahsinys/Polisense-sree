# Polisense-sree

## Front end

The screens live in `frontend`. They are plain JavaScript (React, React Router, and Recharts) and are started with Vite. Node.js is required.

Start the Flask API first. The steps are in `backend/README.md`. It listens on http://127.0.0.1:5000. Vite then forwards every `/api` request to that address, so the browser talks to one origin and the session cookie is sent with `credentials: "include"`.

PowerShell:

```powershell
cd C:\Users\Ahsin\Downloads\Polisense-sree\frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173 .

- `/register` and `/login` create a session and then open `/expenses`.
- `/expenses` loads and saves monthly salary, food, transport, and fuel.
- `/analyse` takes a percent or a rupee change (negative for a decrease) and shows the transport, food, and fuel impact, the total, and the severity. A pasted headline can be extracted first. Confirm fills the percent field with what was understood. An unclear headline leaves that field for manual entry. The What If slider runs from 0% to 50% with Increase and Decrease. It calls the same calculate endpoint, so those figures match a typed percent.
- `/dashboard` shows that result as a bar chart, with a pie chart option, plus the total and the severity. It uses the latest saved analysis when the API has one. If that row has a percent but not the rupee impacts, the page recalculates with `POST /api/analysis/calculate`, which reads the saved expenses. With no expenses or no analysis, the page links to `/expenses`.
- `/trends` charts stored petrol prices. CPI transport and food can be shown on a second scale. From and To narrow the dates, and an empty range says that no data is stored.
- `/analyse` can save the result that is on screen. After Confirm, Submit for review stores that headline reading as Pending. `/history` lists saved analyses, newest first, and each one has Delete. It also lists Approved and Corrected headline readings.
- `/admin/import` is shown in the top bar only for an admin. It uploads a petrol or CPI `.csv` and lists how many rows were saved or rejected. A signed-in user who is not an admin sees "Admins only". `/admin/review` is the same kind of admin page: it lists Pending readings and can approve, correct, or reject each one.

The top bar has Logout once you are signed in. A visit to a signed-in page without a session returns you to `/login`.

Stop the dev server with Ctrl+C.
