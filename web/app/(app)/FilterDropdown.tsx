"use client";

import type { ReactNode } from "react";
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { SearchIcon } from "./icons";
import { useLocale } from "./useLocale";

export interface FilterDropdownOption {
  /** Valor enviado al backend ("" para "todos"). */
  name: string;
  /** Texto a mostrar; si falta, se usa `name`. */
  label?: string;
  count?: number;
  /** Icono por imagen (ej. el icon_url de RA para consolas). */
  icon_url?: string | null;
  /** Icono por componente (ej. lucide-react) -- para categorias sin icono propio. */
  icon?: ReactNode;
}

export default function FilterDropdown({
  options,
  label,
  value,
  selected,
  onChange,
  searchable = false,
  pillClassName = "pill",
}: {
  options: FilterDropdownOption[];
  /** Texto del boton cuando no hay ninguna opcion seleccionada. */
  label: string;
  /** true si el valor seleccionado actual pertenece a esta lista. */
  selected: boolean;
  value: string;
  onChange: (name: string) => void;
  /** Muestra el input de busqueda -- solo vale la pena con listas largas (ej. consolas). */
  searchable?: boolean;
  /** Clase del boton trigger ("pill" para filtros primarios, "pill-secondary" para los de atributos del juego). */
  pillClassName?: string;
}) {
  const { t } = useLocale();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  // Posicion calculada a mano y el panel va en un portal a <body>: .pill-row
  // tiene overflow-x: auto, que en CSS tambien clippea verticalmente -- un
  // panel position:absolute anidado ahi adentro queda invisible/inclickeable
  // mas alla de la altura de la fila, sin importar su z-index.
  // El panel usa position:absolute (coordenadas de documento, no de viewport)
  // sumando window.scroll{X,Y} a getBoundingClientRect() -- con position:fixed
  // quedaba "pegado" a la pantalla al scrollear en vez de seguir al boton.
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  function close() {
    setOpen(false);
    setQuery("");
  }

  function toggle() {
    if (!open && triggerRef.current) {
      const r = triggerRef.current.getBoundingClientRect();
      setPos({ top: r.bottom + 6 + window.scrollY, left: r.left + window.scrollX });
    }
    setOpen((v) => !v);
  }

  useEffect(() => {
    if (!open) return;
    function onDocClick(e: MouseEvent) {
      const target = e.target as Node;
      if (panelRef.current?.contains(target)) return;
      if (triggerRef.current?.contains(target)) return;
      close();
    }
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, [open]);

  useEffect(() => {
    if (open && searchable) inputRef.current?.focus();
  }, [open, searchable]);

  const filtered = searchable
    ? options.filter((o) => (o.label ?? o.name).toLowerCase().includes(query.toLowerCase()))
    : options;
  const selectedOption = selected ? options.find((o) => o.name === value) : undefined;

  return (
    <>
      <button type="button" ref={triggerRef} className={`${pillClassName}${selected ? " active" : ""}`} onClick={toggle}>
        {selectedOption?.icon_url && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={selectedOption.icon_url} alt="" className="pill-icon" />
        )}
        {selectedOption?.icon}
        {selected ? selectedOption?.label ?? value : label}
      </button>
      {open &&
        pos &&
        createPortal(
          <div className="console-dropdown" ref={panelRef} style={{ top: pos.top, left: pos.left }}>
            {searchable && (
              <div className="console-dropdown-search">
                <SearchIcon />
                <input
                  ref={inputRef}
                  type="text"
                  placeholder={t("dropdown.searchConsole")}
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Escape") close();
                  }}
                />
              </div>
            )}
            <div
              className="console-dropdown-list"
              onKeyDown={(e) => {
                if (e.key === "Escape") close();
              }}
            >
              {filtered.length === 0 && <div className="console-dropdown-empty">{t("common.noResults")}</div>}
              {filtered.map((o) => (
                <button
                  key={o.name}
                  type="button"
                  className={`console-dropdown-item${value === o.name ? " active" : ""}`}
                  onClick={() => {
                    onChange(o.name);
                    close();
                  }}
                >
                  <span className="console-dropdown-item-label">
                    {o.icon_url && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img src={o.icon_url} alt="" className="console-dropdown-icon" />
                    )}
                    {o.icon}
                    {o.label ?? o.name}
                  </span>
                  {o.count != null && <span className="console-dropdown-count">{o.count}</span>}
                </button>
              ))}
            </div>
          </div>,
          document.body,
        )}
    </>
  );
}
