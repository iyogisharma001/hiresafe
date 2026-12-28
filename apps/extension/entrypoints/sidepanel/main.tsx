import { createRoot } from "react-dom/client";
import { Panel } from "../../components/Panel";
import "./style.css";

// No StrictMode: in development it mounts twice, and the chosen text is handed over only once.
createRoot(document.getElementById("root")!).render(<Panel />);
