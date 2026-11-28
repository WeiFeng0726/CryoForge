import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./style.css";
import "./workbench.css";
import "./paper-theme.css";
import "./structure-controls.css";

createRoot(document.getElementById("root")).render(<App />);
