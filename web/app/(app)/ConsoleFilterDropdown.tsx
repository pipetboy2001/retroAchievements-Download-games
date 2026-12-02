"use client";

import FilterDropdown from "./FilterDropdown";
import type { ConsoleCount } from "./types";

export default function ConsoleFilterDropdown({
  consoles,
  label,
  value,
  selected,
  onChange,
}: {
  consoles: ConsoleCount[];
  /** Texto del boton cuando no hay ninguna consola de esta lista seleccionada (ej. el nombre de la compania). */
  label: string;
  /** true si el valor seleccionado actual pertenece a esta lista. */
  selected: boolean;
  value: string;
  onChange: (name: string) => void;
}) {
  const options = consoles.map((c) => ({ name: c.name, label: c.name, count: c.count, icon_url: c.icon_url }));
  return (
    <FilterDropdown options={options} label={label} value={value} selected={selected} onChange={onChange} searchable />
  );
}
