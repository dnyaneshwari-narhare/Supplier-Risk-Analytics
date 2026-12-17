import React from "react";

export function Status({ state, children }) {
  if (state.loading) return <p className="muted">Loading…</p>;
  if (state.error) return <p className="error" role="alert">{state.error.message}</p>;
  return children;
}

export const typeClass = (name = "") =>
  name.startsWith("fact_") ? "fact" : name.startsWith("dim_") ? "dim" : name.startsWith("ref_") ? "ref" : "other";
