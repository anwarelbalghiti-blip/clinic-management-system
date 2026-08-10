import { useEffect, useMemo, useState } from "react";
import { ArrowUpDown, ChevronLeft, ChevronRight, Pencil, Search, Trash2 } from "lucide-react";

function DataTable({ columns, rows, onEdit, onDelete, canEdit = true, canDelete = true }) {
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState(columns[0]?.key || "id");
  const [sortDirection, setSortDirection] = useState("asc");
  const [page, setPage] = useState(1);
  const pageSize = 8;

  const filteredRows = useMemo(() => {
    const q = query.trim().toLowerCase();
    const result = rows.filter((row) =>
      columns.some((column) => String(row[column.key] ?? "").toLowerCase().includes(q))
    );

    result.sort((a, b) => {
      const left = String(a[sortKey] ?? "").toLowerCase();
      const right = String(b[sortKey] ?? "").toLowerCase();
      return sortDirection === "asc" ? left.localeCompare(right) : right.localeCompare(left);
    });

    return result;
  }, [rows, columns, query, sortKey, sortDirection]);

  const totalPages = Math.max(1, Math.ceil(filteredRows.length / pageSize));
  const visibleRows = filteredRows.slice((page - 1) * pageSize, page * pageSize);

  useEffect(() => {
    if (page > totalPages) setPage(totalPages);
  }, [page, totalPages]);

  function sortBy(key) {
    setPage(1);
    if (sortKey === key) {
      setSortDirection(sortDirection === "asc" ? "desc" : "asc");
      return;
    }
    setSortKey(key);
    setSortDirection("asc");
  }

  function renderCell(row, column) {
    const value = row[column.key] || "-";
    if (column.type === "status") {
      return <span className={`status-badge status-${String(value).toLowerCase()}`}>{value}</span>;
    }
    return value;
  }

  return (
    <section className="table-panel">
      <div className="table-toolbar">
        <label className="search-box">
          <Search size={18} />
          <input
            aria-label="Recherche"
            placeholder="Rechercher dans la liste..."
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setPage(1);
            }}
          />
        </label>
        <span className="result-count">{filteredRows.length} resultat(s)</span>
      </div>

      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column.key}>
                  <button type="button" className="sort-button" onClick={() => sortBy(column.key)}>
                    {column.label}
                    <ArrowUpDown size={14} />
                  </button>
                </th>
              ))}
              {(canEdit || canDelete) && <th>Actions</th>}
            </tr>
          </thead>
          <tbody>
            {visibleRows.map((row) => (
              <tr key={row.id}>
                {columns.map((column) => <td key={column.key}>{renderCell(row, column)}</td>)}
                {(canEdit || canDelete) && (
                  <td className="row-actions">
                    {canEdit && (
                      <button type="button" className="secondary-button" onClick={() => onEdit(row)}>
                        <Pencil size={16} /> Modifier
                      </button>
                    )}
                    {canDelete && (
                      <button type="button" className="danger-button" onClick={() => onDelete(row.id)}>
                        <Trash2 size={16} /> Supprimer
                      </button>
                    )}
                  </td>
                )}
              </tr>
            ))}
            {visibleRows.length === 0 && (
              <tr>
                <td colSpan={columns.length + 1} className="empty-state">
                  Aucune donnee trouvee. Ajuste la recherche ou ajoute un nouvel element.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="pagination">
        <button type="button" className="secondary-button" disabled={page === 1} onClick={() => setPage(page - 1)}>
          <ChevronLeft size={16} /> Precedent
        </button>
        <span>Page {page} / {totalPages}</span>
        <button type="button" className="secondary-button" disabled={page === totalPages} onClick={() => setPage(page + 1)}>
          Suivant <ChevronRight size={16} />
        </button>
      </div>
    </section>
  );
}

export default DataTable;

