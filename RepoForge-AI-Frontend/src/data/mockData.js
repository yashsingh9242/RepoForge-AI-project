const imageSources = [
  "https://images.unsplash.com/photo-1470770841072-f978cf4d019e?auto=format&fit=crop&w=960&q=85",
  "https://images.unsplash.com/photo-1517849845537-4d257902454a?auto=format&fit=crop&w=960&q=85",
  "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=960&q=85",
  "https://images.unsplash.com/photo-1441974231531-c6227db76b6e?auto=format&fit=crop&w=960&q=85",
  "https://images.unsplash.com/photo-1500534623283-312aade485b7?auto=format&fit=crop&w=960&q=85",
  "https://images.unsplash.com/photo-1519608487953-e999c86e7455?auto=format&fit=crop&w=960&q=85",
];

const initialImages = [
  { id: "img-001", name: "Alpine lake at sunrise", category: "Landscapes", prompt: "A crisp alpine lake at sunrise with pine trees and distant mountains", url: imageSources[0], datasetId: "ds-landscape", createdAt: "2026-11-25T10:42:00Z" },
  { id: "img-002", name: "Curious golden retriever", category: "Animals", prompt: "A golden retriever sitting in a sunlit garden", url: imageSources[1], datasetId: "ds-animals", createdAt: "2026-11-25T09:18:00Z" },
  { id: "img-003", name: "Coastal road", category: "Landscapes", prompt: "A winding coastal road above a turquoise sea", url: imageSources[2], datasetId: "ds-landscape", createdAt: "2026-11-24T16:30:00Z" },
  { id: "img-004", name: "Forest canopy", category: "Nature", prompt: "A quiet forest scene with tall trees and dappled light", url: imageSources[3], datasetId: "ds-nature", createdAt: "2026-11-24T11:05:00Z" },
  { id: "img-005", name: "Mountain valley", category: "Landscapes", prompt: "A wide mountain valley beneath a dramatic sky", url: imageSources[4], datasetId: "ds-landscape", createdAt: "2026-11-23T14:12:00Z" },
  { id: "img-006", name: "Twilight sky", category: "Objects", prompt: "A vivid twilight sky over a silhouetted landscape", url: imageSources[5], datasetId: "ds-objects", createdAt: "2026-11-22T13:40:00Z" },
];

const images = [...initialImages];
const tasks = [
  { id: "task-001", imageId: "img-001", type: "Object Identification", question: "What natural feature is visible in the foreground?", answer: "A lake", status: "ready", createdAt: "2026-11-25T11:05:00Z" },
  { id: "task-002", imageId: "img-002", type: "Color Recognition", question: "What is the dominant color of the dog's coat?", answer: "Golden brown", status: "ready", createdAt: "2026-11-25T10:20:00Z" },
  { id: "task-003", imageId: "img-003", type: "Spatial Understanding", question: "Is the road above or below the sea?", answer: "Above the sea", status: "ready", createdAt: "2026-11-24T17:10:00Z" },
  { id: "task-004", imageId: "img-004", type: "Object Counting", question: "How many prominent tree trunks can you see?", answer: "At least four", status: "ready", createdAt: "2026-11-24T11:45:00Z" },
  { id: "task-005", imageId: "img-005", type: "Object Detection", question: "Identify the main landscape elements in the image.", answer: "Mountains, valley, and clouds", status: "ready", createdAt: "2026-11-23T15:00:00Z" },
];

const datasets = [
  { id: "ds-landscape", name: "Landscape Scenes", category: "Landscapes", description: "Natural vistas for spatial and scene-understanding benchmarks.", createdAt: "2026-11-25T10:45:00Z", imageIds: ["img-001", "img-003", "img-005"], taskIds: ["task-001", "task-003", "task-005"] },
  { id: "ds-animals", name: "Everyday Animals", category: "Animals", description: "Common animals with clear colors, poses, and countable features.", createdAt: "2026-11-25T09:25:00Z", imageIds: ["img-002"], taskIds: ["task-002"] },
  { id: "ds-nature", name: "Nature Details", category: "Nature", description: "Forest and plant imagery for object and attribute recognition.", createdAt: "2026-11-24T11:15:00Z", imageIds: ["img-004"], taskIds: ["task-004"] },
  { id: "ds-objects", name: "Visual Starter Set", category: "Objects", description: "A compact starter collection for visual question answering.", createdAt: "2026-11-22T13:50:00Z", imageIds: ["img-006"], taskIds: [] },
];

const evaluations = [
  { id: "eval-001", model: "GPT-4o", datasetId: "ds-landscape", datasetName: "Landscape Scenes", status: "completed", accuracy: 91.4, correct: 32, incorrect: 3, total: 35, createdAt: "2026-11-26T14:32:00Z" },
  { id: "eval-002", model: "Claude 3.5 Sonnet", datasetId: "ds-landscape", datasetName: "Landscape Scenes", status: "completed", accuracy: 85.7, correct: 30, incorrect: 5, total: 35, createdAt: "2026-11-26T13:10:00Z" },
  { id: "eval-003", model: "Gemini 2.0 Flash", datasetId: "ds-animals", datasetName: "Everyday Animals", status: "completed", accuracy: 82.9, correct: 29, incorrect: 6, total: 35, createdAt: "2026-11-25T16:48:00Z" },
  { id: "eval-004", model: "GPT-4o", datasetId: "ds-nature", datasetName: "Nature Details", status: "completed", accuracy: 88.6, correct: 31, incorrect: 4, total: 35, createdAt: "2026-11-24T12:15:00Z" },
];

const reports = [
  { id: "report-001", name: "Landscape model benchmark", type: "Evaluation", status: "ready", createdAt: "2026-11-26T14:40:00Z" },
  { id: "report-002", name: "Weekly task quality summary", type: "Task summary", status: "ready", createdAt: "2026-11-25T17:20:00Z" },
];

const delay = () => new Promise((resolve) => window.setTimeout(resolve, 180));
const findImage = (id) => images.find((image) => image.id === id);
const findDataset = (id) => {
  const dataset = datasets.find((item) => item.id === String(id));
  if (!dataset) return null;
  return {
    ...dataset,
    images: dataset.imageIds.map(findImage).filter(Boolean),
    tasks: tasks.filter((task) => dataset.taskIds.includes(task.id)),
    imageCount: dataset.imageIds.length,
    taskCount: dataset.taskIds.length,
  };
};
const today = () => new Date().toISOString();

export const mockApi = {
  async getDashboard() {
    await delay();
    const total = evaluations.reduce((sum, item) => sum + item.total, 0);
    const correct = evaluations.reduce((sum, item) => sum + item.correct, 0);
    return {
      metrics: { totalImages: images.length, totalTasks: tasks.length, totalDatasets: datasets.length, modelsEvaluated: new Set(evaluations.map((item) => item.model)).size },
      accuracy: total ? Math.round((correct / total) * 1000) / 10 : 0,
      recentActivities: [
        { id: "activity-1", title: "GPT-4o evaluation completed", detail: "Landscape Scenes · 91.4% accuracy", type: "evaluation", createdAt: evaluations[0].createdAt },
        { id: "activity-2", title: "New image added to Everyday Animals", detail: "Image generation · Animals", type: "image", createdAt: images[1].createdAt },
        { id: "activity-3", title: "Visual tasks generated", detail: "5 reference answers verified", type: "task", createdAt: tasks[0].createdAt },
      ],
      generationTrend: [
        { label: "Nov 21", images: 4, tasks: 8 }, { label: "Nov 22", images: 7, tasks: 11 },
        { label: "Nov 23", images: 5, tasks: 9 }, { label: "Nov 24", images: 9, tasks: 14 },
        { label: "Nov 25", images: 8, tasks: 17 }, { label: "Nov 26", images: 12, tasks: 21 },
      ],
      categoryPerformance: [
        { label: "Object counting", accuracy: 89 }, { label: "Detection", accuracy: 84 },
        { label: "Color", accuracy: 93 }, { label: "Spatial", accuracy: 81 }, { label: "Identification", accuracy: 88 },
      ],
    };
  },
  async getImages() { await delay(); return { items: [...images] }; },
  async generateImages(payload) {
    await delay();
    const count = Math.max(1, Math.min(12, Number(payload.quantity) || 1));
    const startingCount = images.length;
    const added = Array.from({ length: count }, (_, index) => {
      const id = `img-${Date.now()}-${index}`;
      const image = {
        id,
        name: `${payload.category} concept ${startingCount + index + 1}`,
        category: payload.category,
        prompt: payload.prompt,
        url: imageSources[(startingCount + index) % imageSources.length],
        datasetId: "",
        createdAt: today(),
      };
      images.unshift(image);
      return image;
    });
    return { status: "completed", items: added };
  },
  async getTasks() { await delay(); return { items: [...tasks] }; },
  async getRepositories() { await delay(); return { items: [] }; },
  async getTask(id) {
    await delay();
    const task = tasks.find((item) => item.id === String(id));
    return task ? { ...task, title: task.question, description: task.question, instructions: task.question, solutionStatus: task.status } : null;
  },
  async getGeneration(id) { await delay(); return { id, status: "completed", progress: 100, tasks: [] }; },
  async getValidations() { await delay(); return { items: [] }; },
  async generateTasks(payload) {
    await delay();
    const selected = (payload.imageIds || []).map(findImage).filter(Boolean);
    const sourceImages = selected.length ? selected : images.slice(0, 1);
    const types = payload.taskTypes?.length ? payload.taskTypes : ["Object Identification"];
    const generated = sourceImages.flatMap((image, imageIndex) =>
      types.map((type, typeIndex) => {
        const questions = {
          "Object Counting": ["How many prominent subjects are visible?", "Count the main objects in the scene."],
          "Object Detection": ["Which key objects can you identify in this image?", "What is the most noticeable object in the scene?"],
          "Color Recognition": ["What is the dominant color in the image?", "Which color stands out most in the scene?"],
          "Spatial Understanding": ["Where is the main subject positioned in the scene?", "What is in the foreground of the image?"],
          "Object Identification": ["What is the main subject of this image?", "Which natural feature is most prominent?"],
        };
        const answers = {
          "Object Counting": "One prominent subject",
          "Object Detection": image.category === "Animals" ? "A dog and garden" : "Landscape, trees, and sky",
          "Color Recognition": image.category === "Animals" ? "Golden brown" : "Blue and green",
          "Spatial Understanding": "Near the center of the image",
          "Object Identification": image.name,
        };
        return {
          id: `task-${Date.now()}-${imageIndex}-${typeIndex}`,
          imageId: image.id,
          type,
          question: questions[type]?.[imageIndex % 2] || "Describe the main subject in the image.",
          answer: answers[type] || image.name,
          status: "ready",
          createdAt: today(),
        };
      }),
    );
    tasks.unshift(...generated);
    if (payload.datasetId) {
      const dataset = datasets.find((item) => item.id === String(payload.datasetId));
      if (dataset) dataset.taskIds.unshift(...generated.map((task) => task.id));
    }
    return { status: "completed", items: generated };
  },
  async getDatasets() {
    await delay();
    return { items: datasets.map((dataset) => ({ ...dataset, imageCount: dataset.imageIds.length, taskCount: dataset.taskIds.length })) };
  },
  async getDataset(id) { await delay(); return findDataset(id); },
  async getEvaluations() { await delay(); return { items: [...evaluations] }; },
  async getEvaluation(id) { await delay(); return evaluations.find((item) => item.id === String(id)) || null; },
  async createEvaluation(payload) {
    await delay();
    const dataset = findDataset(payload.datasetId);
    const count = Math.max(1, dataset?.taskCount || 5);
    const accuracy = Math.round((78 + Math.random() * 18) * 10) / 10;
    const total = Math.max(count, 5);
    const correct = Math.round(total * accuracy / 100);
    const evaluation = {
      id: `eval-${Date.now()}`,
      model: payload.model,
      datasetId: payload.datasetId,
      datasetName: dataset?.name || "Selected dataset",
      status: "completed",
      accuracy: Math.round((correct / total) * 1000) / 10,
      correct,
      incorrect: total - correct,
      total,
      createdAt: today(),
    };
    evaluations.unshift(evaluation);
    return evaluation;
  },
  async getResults() {
    await delay();
    return {
      items: evaluations.map((evaluation, index) => ({
        ...evaluation,
        taskType: ["Object Identification", "Color Recognition", "Spatial Understanding", "Object Counting", "Object Detection"][index % 5],
        sampleQuestion: tasks[index % Math.max(tasks.length, 1)]?.question || "What is the main subject?",
        sampleAnswer: index % 2 ? "A correct visual description" : "The model missed a scene detail",
        expectedAnswer: tasks[index % Math.max(tasks.length, 1)]?.answer || "Landscape and trees",
      })),
    };
  },
  async getReports() { await delay(); return { items: [...reports] }; },
  async downloadReport(id) {
    await delay();
    const report = reports.find((item) => item.id === String(id));
    if (!report) throw new Error("Report not found.");
    const rows = [["Model", "Dataset", "Accuracy", "Correct", "Incorrect", "Created at"], ...evaluations.map((item) => [item.model, item.datasetName, `${item.accuracy}%`, item.correct, item.incorrect, item.createdAt])];
    return {
      data: new Blob([rows.map((row) => row.map((field) => `"${String(field).replaceAll('"', '""')}"`).join(",")).join("\n")], { type: "text/csv" }),
      headers: { "content-disposition": `attachment; filename="${report.id}.csv"` },
    };
  },
};

export const demoImageSources = imageSources;
