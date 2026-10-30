import { Component, StrictMode, type ErrorInfo, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

const root = document.getElementById("root");
if (!root) throw new Error("root missing");

class Boundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  constructor(props: { children: ReactNode }) {
    super(props);
    this.state = { error: null };
  }
  static getDerivedStateFromError(error: Error) { return { error }; }
  override componentDidCatch(error: Error, info: ErrorInfo) {
    console.error(error, info.componentStack);
  }
  override render() {
    if (this.state.error) {
      return (
        <pre style={{ color: "#FF6B7A", padding: 24, whiteSpace: "pre-wrap" }}>
          {this.state.error.stack}
        </pre>
      );
    }
    return this.props.children;
  }
}

void import("./App")
  .then(({ default: App }) => {
    createRoot(root).render(
      <StrictMode>
        <Boundary>
          <App />
        </Boundary>
      </StrictMode>,
    );
  })
  .catch((err: unknown) => {
    root.textContent = err instanceof Error ? (err.stack ?? err.message) : String(err);
  });
