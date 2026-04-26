import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { STLLoader } from "three/addons/loaders/STLLoader.js";

const dropZone = document.getElementById("drop-zone");
const fileInput = document.getElementById("file-input");
const results = document.getElementById("results");
const errorBox = document.getElementById("error");
const filenameEl = document.getElementById("filename");
const statsList = document.getElementById("stats-list");
const warningsEl = document.getElementById("warnings");
const viewerContainer = document.getElementById("viewer-container");

let scene, camera, renderer, controls, currentMesh;

function initViewer() {
  if (renderer) return;
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x161b22);

  const w = viewerContainer.clientWidth;
  const h = viewerContainer.clientHeight;
  camera = new THREE.PerspectiveCamera(45, w / h, 0.1, 5000);
  camera.position.set(80, 80, 80);

  renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(window.devicePixelRatio);
  renderer.setSize(w, h);
  viewerContainer.appendChild(renderer.domElement);

  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;

  const ambient = new THREE.AmbientLight(0xffffff, 0.5);
  scene.add(ambient);
  const dir = new THREE.DirectionalLight(0xffffff, 0.8);
  dir.position.set(1, 1, 1);
  scene.add(dir);

  const grid = new THREE.GridHelper(200, 20, 0x30363d, 0x30363d);
  scene.add(grid);

  window.addEventListener("resize", onResize);
  animate();
}

function onResize() {
  if (!renderer) return;
  const w = viewerContainer.clientWidth;
  const h = viewerContainer.clientHeight;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h);
}

function animate() {
  requestAnimationFrame(animate);
  controls.update();
  renderer.render(scene, camera);
}

function showMesh(arrayBuffer) {
  initViewer();
  if (currentMesh) {
    scene.remove(currentMesh);
    currentMesh.geometry.dispose();
    currentMesh.material.dispose();
  }
  const loader = new STLLoader();
  const geometry = loader.parse(arrayBuffer);
  geometry.computeVertexNormals();
  geometry.center();

  const material = new THREE.MeshStandardMaterial({
    color: 0x58a6ff,
    metalness: 0.1,
    roughness: 0.6,
    flatShading: true,
  });
  currentMesh = new THREE.Mesh(geometry, material);
  scene.add(currentMesh);

  geometry.computeBoundingBox();
  const bbox = geometry.boundingBox;
  const size = bbox.getSize(new THREE.Vector3()).length();
  const dist = size * 1.5;
  camera.position.set(dist, dist, dist);
  camera.lookAt(0, 0, 0);
  controls.target.set(0, 0, 0);
  controls.update();
}

function fmt(n, decimals = 2) {
  return Number(n).toLocaleString(undefined, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function fmtXYZ(arr) {
  return `(${fmt(arr[0])}, ${fmt(arr[1])}, ${fmt(arr[2])}) mm`;
}

function renderStats(payload) {
  const { stats, overhang } = payload;
  filenameEl.textContent = payload.filename;
  statsList.innerHTML = "";
  const rows = [
    ["vertices", stats.num_vertices.toLocaleString()],
    ["faces", stats.num_faces.toLocaleString()],
    ["bbox min", fmtXYZ(stats.bbox_min)],
    ["bbox max", fmtXYZ(stats.bbox_max)],
    ["extents", fmtXYZ(stats.extents)],
    ["volume", `${fmt(stats.volume_cm3)} cm³`],
    ["surface area", `${fmt(stats.surface_area_mm2)} mm²`],
    ["watertight", stats.is_watertight ? "yes" : "no"],
    [`overhang faces (>${overhang.angle_deg.toFixed(0)}°)`, `${(overhang.ratio * 100).toFixed(1)}%`],
  ];
  for (const [k, v] of rows) {
    const dt = document.createElement("dt");
    dt.textContent = k;
    const dd = document.createElement("dd");
    dd.textContent = v;
    statsList.appendChild(dt);
    statsList.appendChild(dd);
  }
  warningsEl.innerHTML = "";
  for (const w of payload.warnings || []) {
    const div = document.createElement("div");
    div.className = "warning";
    div.textContent = w;
    warningsEl.appendChild(div);
  }
}

function showError(msg) {
  errorBox.textContent = msg;
  errorBox.classList.remove("hidden");
}

function clearError() {
  errorBox.classList.add("hidden");
  errorBox.textContent = "";
}

async function handleFile(file) {
  clearError();
  const buffer = await file.arrayBuffer();

  // Run analysis (server) and 3D preview (client) in parallel.
  const formData = new FormData();
  formData.append("file", file);

  const previewBuffer = buffer.slice(0);
  showMesh(previewBuffer);
  results.classList.remove("hidden");

  try {
    const res = await fetch("/api/analyze", { method: "POST", body: formData });
    if (!res.ok) {
      const detail = await res.text();
      throw new Error(`Server error ${res.status}: ${detail}`);
    }
    const payload = await res.json();
    renderStats(payload);
  } catch (err) {
    showError(err.message);
  }
}

dropZone.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", (e) => {
  if (e.target.files[0]) handleFile(e.target.files[0]);
});

["dragenter", "dragover"].forEach((evt) =>
  dropZone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropZone.classList.add("dragging");
  })
);
["dragleave", "drop"].forEach((evt) =>
  dropZone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropZone.classList.remove("dragging");
  })
);
dropZone.addEventListener("drop", (e) => {
  const file = e.dataTransfer.files[0];
  if (file) handleFile(file);
});
