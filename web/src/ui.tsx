import { ChevronDown, X } from "lucide-react";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
export function Select({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: Record<string, string>;
  onChange: (v: string) => void;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      <span className="select-box">
        <select value={value} onChange={(e) => onChange(e.target.value)}>
          {Object.entries(options).map(([v, n]) => (
            <option key={v} value={v}>
              {n}
            </option>
          ))}
        </select>
        <ChevronDown size={14} />
      </span>
    </label>
  );
}
export function NumberField({
  label,
  value,
  onChange,
  unit,
  min,
  max,
  step = "any",
  nullable = false,
}: {
  label: string;
  value: number | null;
  onChange: (v: number) => void;
  unit?: string;
  min?: number;
  max?: number;
  step?: number | "any";
  nullable?: boolean;
}) {
  const [draft, setDraft] = useState(
    value === null ? "" : String(+value.toPrecision(10)),
  );
  const id = useId();
  useEffect(
    () => setDraft(value === null ? "" : String(+value.toPrecision(10))),
    [value],
  );
  return (
    <label className="field" htmlFor={id}>
      <span>{label}</span>
      <span className="number-box">
        <input
          id={id}
          type="number"
          value={draft}
          step={step}
          min={min}
          max={max}
          placeholder={nullable ? "No limit" : ""}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") e.currentTarget.blur();
          }}
          onBlur={(e) => {
            if (draft.trim() === "" && nullable) {
              onChange(NaN);
              return;
            }
            const n = Number(draft);
            if (
              draft.trim() !== "" &&
              Number.isFinite(n) &&
              e.currentTarget.checkValidity()
            ) {
              onChange(n);
            } else {
              e.currentTarget.reportValidity();
              setDraft(value === null ? "" : String(value));
            }
          }}
        />
        {unit && <small>{unit}</small>}
      </span>
    </label>
  );
}
export function Modal({
  title,
  children,
  close,
  wide = false,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
  wide?: boolean;
}) {
  const box = useRef<HTMLDialogElement>(null);
  const id = useId();
  const onClose = useRef(close);
  onClose.current = close;
  useEffect(() => {
    const d = box.current!;
    d.showModal();
    const before = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = before;
      d.close();
    };
  }, []);
  return (
    <dialog
      className={"modal " + (wide ? "wide" : "")}
      ref={box}
      aria-labelledby={id}
      onCancel={(e) => {
        e.preventDefault();
        onClose.current();
      }}
      onClick={(e) => {
        if (e.target === box.current) onClose.current();
      }}
    >
      <div className="dialog-inner">
        <div className="modal-head">
          <h2 id={id}>{title}</h2>
          <button
            className="icon-btn"
            onClick={close}
            aria-label="Close dialog"
          >
            <X size={18} />
          </button>
        </div>
        <div className="modal-body">{children}</div>
      </div>
    </dialog>
  );
}
export function Status({
  children,
  kind = "good",
}: {
  children: ReactNode;
  kind?: "good" | "warn" | "neutral" | "blue";
}) {
  return (
    <span className={"status " + kind}>
      <i />
      {children}
    </span>
  );
}
export function Segments<T extends string>({
  value,
  items,
  change,
  label,
}: {
  value: T;
  items: { id: T; label: string; icon?: ReactNode }[];
  change: (v: T) => void;
  label: string;
}) {
  return (
    <div className="segments" role="group" aria-label={label}>
      {items.map((x) => (
        <button
          key={x.id}
          className={value === x.id ? "on" : ""}
          aria-pressed={value === x.id}
          onClick={() => change(x.id)}
        >
          {x.icon}
          {x.label}
        </button>
      ))}
    </div>
  );
}
export function Row({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="data-row">
      <span>{label}</span>
      <strong>{children}</strong>
    </div>
  );
}
