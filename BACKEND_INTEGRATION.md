# Visual Task Factory — Backend Integration Handover

## 1. Frontend overview

Visual Task Factory is an existing React 18 + Vite single-page application. It creates a visual benchmark workflow: synthetic image requests, question/reference-answer tasks, dataset browsing, model evaluations, and analytics/report exports.

The frontend does not generate images or run models itself. Until `VITE_API_BASE_URL` is configured, its API service uses in-memory demo data from `src/data/mockData.js`; no server or database is required to run the UI. Setting the API base URL switches the service to HTTP requests without changing the pages.

## 2. Project structure

```text
components/
  AppShell.jsx        Responsive sidebar, navigation, top bar
  Icon.jsx            Shared inline SVG icon set
  UI.jsx              Buttons, headings, panels, statuses and state components
css/
  style.css           Existing dashboard styles plus Visual Task Factory styles
js/
  script.jsx          React DOM entry point
src/
  App.jsx              Routes
  api/
    client.js          Axios service methods and demo/live routing
  data/
    mockData.js        Centralized sample records and in-memory demo operations
  pages/
    DashboardPage.jsx
    ImagesPage.jsx
    TasksPage.jsx
    DatasetsPage.jsx
    EvaluationsPage.jsx
    ReportsPage.jsx    Results & analytics page
    RepositoriesPage.jsx, TaskDetailPage.jsx, ValidationPage.jsx
                       Retained legacy routes, not part of the current navigation
```

## 3. Pages and API mapping

| Frontend page | User-visible data/actions | API operations |
| --- | --- | --- |
| Dashboard (`/`) | Image/task/dataset/model counts, average accuracy, activity, generation trend, category accuracy | `GET /dashboard` |
| Image generation (`/images`) | Image family, prompt, quantity; create request and preview resulting images | `GET /images`, `POST /images/generate` |
| Task generation (`/tasks`) | Choose one image or a dataset; choose task types; display generated questions, reference answers and statuses | `GET /images`, `GET /datasets`, `GET /tasks`, `POST /tasks/generate` |
| Datasets (`/datasets`) | Search/filter collections; view counts, images, associated questions and answers | `GET /datasets`, `GET /datasets/{id}` |
| Model evaluation (`/evaluations`) | Choose model and dataset; start evaluation; compare accuracy and review run history | `GET /datasets`, `GET /evaluations`, `POST /evaluations` |
| Results & analytics (`/results`, `/reports`) | Overall accuracy, correct/incorrect totals, model comparison, task-category accuracy, result history and export | `GET /results`, `GET /reports`, `GET /reports/{id}/download` |

List responses may be a raw JSON array or an object containing `items` (or `data`). Errors should return a JSON `message` or `detail` so the UI can show a useful error state.

## 4. Proposed endpoint contract

All paths below are relative to the configured API base URL (for example `http://localhost:8000/api`). These are frontend expectations and can be adjusted in `src/api/client.js` if route names change.

| Method | Endpoint | Purpose / frontend consumer |
| --- | --- | --- |
| `GET` | `/dashboard` | Dashboard metrics, charts and activity |
| `POST` | `/images/generate` | Start image generation |
| `GET` | `/images` | Image library and task source options |
| `GET` | `/tasks` | Visual task list |
| `POST` | `/tasks/generate` | Create questions and verifiable reference answers |
| `GET` | `/datasets` | Dataset list and counts |
| `GET` | `/datasets/{id}` | Dataset details, images and associated tasks |
| `POST` | `/evaluations` | Start a model evaluation |
| `GET` | `/evaluations` | Evaluation history and model comparison |
| `GET` | `/evaluations/{id}` | Evaluation detail (reserved for a detail view) |
| `GET` | `/results` | Detailed answer/evaluation rows for analytics |
| `GET` | `/reports` | Available downloadable reports |
| `GET` | `/reports/{id}/download` | Download report file (CSV or another browser-supported format) |

### Request examples

`POST /images/generate`

```json
{
  "category": "Landscapes",
  "prompt": "A winding coastal road above a turquoise sea",
  "quantity": 4
}
```

`POST /tasks/generate` (dataset source)

```json
{
  "datasetId": "ds-landscape",
  "imageIds": ["img-001", "img-003"],
  "taskTypes": ["Object Counting", "Color Recognition", "Spatial Understanding"]
}
```

For a single-image source, send that image ID in `imageIds`; `datasetId` may be omitted.

`POST /evaluations`

```json
{
  "model": "GPT-4o",
  "datasetId": "ds-landscape"
}
```

### Response examples

`GET /dashboard`

```json
{
  "metrics": {
    "totalImages": 48,
    "totalTasks": 126,
    "totalDatasets": 7,
    "modelsEvaluated": 4
  },
  "accuracy": 87.6,
  "recentActivities": [
    {
      "id": "activity-42",
      "title": "GPT-4o evaluation completed",
      "detail": "Landscape Scenes · 91.4% accuracy",
      "type": "evaluation",
      "createdAt": "2026-11-26T14:32:00Z"
    }
  ],
  "generationTrend": [
    { "label": "Nov 26", "images": 12, "tasks": 21 }
  ],
  "categoryPerformance": [
    { "label": "Object counting", "accuracy": 89 }
  ]
}
```

`POST /images/generate` response

```json
{
  "status": "completed",
  "items": [
    {
      "id": "img-105",
      "name": "Coastal road 1",
      "category": "Landscapes",
      "prompt": "A winding coastal road above a turquoise sea",
      "url": "https://cdn.example.test/images/img-105.webp",
      "datasetId": "ds-landscape",
      "createdAt": "2026-11-27T10:00:00Z"
    }
  ]
}
```

`GET /tasks` and `POST /tasks/generate` response

```json
{
  "items": [
    {
      "id": "task-213",
      "imageId": "img-105",
      "type": "Spatial Understanding",
      "question": "Is the road above or below the sea?",
      "answer": "Above the sea",
      "status": "ready",
      "createdAt": "2026-11-27T10:05:00Z"
    }
  ]
}
```

`GET /datasets` response; `GET /datasets/{id}` should return these fields plus `images` and `tasks` (or equivalent populated relations).

```json
{
  "items": [
    {
      "id": "ds-landscape",
      "name": "Landscape Scenes",
      "category": "Landscapes",
      "description": "Natural vistas for spatial and scene-understanding benchmarks.",
      "imageCount": 18,
      "taskCount": 42,
      "createdAt": "2026-11-25T10:45:00Z"
    }
  ]
}
```

`POST /evaluations`, `GET /evaluations`, and `GET /evaluations/{id}`

```json
{
  "id": "eval-100",
  "model": "GPT-4o",
  "datasetId": "ds-landscape",
  "datasetName": "Landscape Scenes",
  "status": "completed",
  "accuracy": 91.4,
  "correct": 32,
  "incorrect": 3,
  "total": 35,
  "createdAt": "2026-11-27T10:15:00Z"
}
```

`GET /results`

```json
{
  "items": [
    {
      "id": "eval-100",
      "model": "GPT-4o",
      "datasetName": "Landscape Scenes",
      "status": "completed",
      "accuracy": 91.4,
      "correct": 32,
      "incorrect": 3,
      "total": 35,
      "taskType": "Spatial Understanding",
      "sampleQuestion": "Is the road above or below the sea?",
      "sampleAnswer": "Above the sea",
      "expectedAnswer": "Above the sea",
      "createdAt": "2026-11-27T10:15:00Z"
    }
  ]
}
```

`GET /reports`

```json
{
  "items": [
    {
      "id": "report-12",
      "name": "Landscape model benchmark",
      "type": "Evaluation",
      "status": "ready",
      "createdAt": "2026-11-27T10:20:00Z"
    }
  ]
}
```

`GET /reports/{id}/download` returns the report bytes, with an optional `Content-Disposition: attachment; filename="benchmark.csv"` header.

## 5. Required fields

| Resource | Required fields consumed by the UI | Optional/useful fields |
| --- | --- | --- |
| Dashboard | `metrics.totalImages`, `totalTasks`, `totalDatasets`, `modelsEvaluated`; `accuracy`; `recentActivities`; `generationTrend`; `categoryPerformance` | Additional metrics/activity metadata |
| Image | `id`, `url` | `name`, `category`, `prompt`, `datasetId`, `createdAt` |
| Task | `id`, `imageId`, `type`, `question`, `answer`, `status` | `createdAt`, confidence/metadata |
| Dataset | `id`, `name`, `imageCount`, `taskCount` | `category`, `description`, `createdAt`; detail response `images[]`, `tasks[]` |
| Evaluation | `id`, `model`, `datasetId`, `datasetName`, `status`, `accuracy`, `correct`, `incorrect`, `total`, `createdAt` | Progress, duration, per-category breakdown |
| Result row | Evaluation fields plus `taskType`, `sampleQuestion`, `sampleAnswer`, `expectedAnswer` | Per-answer IDs, latency and error details |
| Report | `id`, `name`, `status` | `type`, `createdAt`, filename / content metadata |

Status values should be human-readable or use common values such as `pending`, `running`, `completed`, `failed`, and `ready`.

## 6. API base URL and connection steps

1. Start the backend with the agreed routes and enable CORS for the Vite origin (usually `http://localhost:5173`).
2. Copy `.env.example` to `.env.local` in the frontend root.
3. Set `VITE_API_BASE_URL` to the backend API root, including any prefix such as `/api`, e.g. `VITE_API_BASE_URL=http://localhost:8000/api`.
4. Restart `npm run dev`. The app uses the API service when this variable is non-empty; leave it unset to return to standalone demo mode.
5. If the backend chooses different route names, update only the methods in `src/api/client.js`. Keep response fields aligned with the contract above or add normalization in that service layer.
6. Verify browser CORS, JSON error responses, image URL accessibility, and the report download response.

The proposed POST calls return the completed resource/result for this frontend. If image or task generation is asynchronous, return a generation ID and status/progress, then agree on a polling endpoint before enabling that interaction; no polling route is currently part of the requested contract.

## 7. Assumptions and pending coordination

- The API base URL points at an API root; the client appends the listed paths.
- List resources return either arrays or `{ "items": [...] }`.
- Image `url` values are browser-accessible HTTP(S) URLs and permit display from the frontend origin.
- Accuracy is expressed as a percentage from 0 to 100. `correct + incorrect` should equal `total`.
- Evaluation creation returns a result synchronously for the current UI flow; async progress semantics need a separately agreed endpoint/contract.
- The frontend supplies a suggested list of model names and task categories. The backend team should confirm supported model identifiers and whether the display labels map to separate provider/model IDs.
- Demo generation/evaluation is illustrative only; actual synthetic image generation and model inference remain backend responsibilities.
- The legacy repository, task-detail and validation components remain in the project for compatibility, but are not part of the new navigation or proposed visual-task API.
