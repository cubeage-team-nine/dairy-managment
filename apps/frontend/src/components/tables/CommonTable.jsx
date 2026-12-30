
function CommonTable({ columns = [], data = [], mobileCards = false }) {
  return (
    <div tabIndex={0} role="region" aria-label="Scrollable records" className="dairy-table overflow-x-auto rounded-xl border border-[#e2e3dd] bg-white shadow-sm">
      <table className={mobileCards ? "dairy-card-table w-full text-left text-sm sm:min-w-max" : "w-full min-w-max text-left text-sm"}>
        <thead>
          <tr className="border-b border-[#e8e9e3] bg-primary-soft">
            {columns.map(col => (
              <th scope="col" key={col.key} className="whitespace-nowrap px-6 py-4 text-xs font-bold text-[#828984]">
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.map((row, index) => (
            <tr key={row.id ?? index} className={`border-b border-[#ecede7] last:border-0 hover:bg-[#f3f4ef] ${index % 2 ? 'bg-[#faf9f6]' : 'bg-white'}`}>
              {columns.map(col => (
                <td key={col.key} data-label={mobileCards ? col.label : undefined} className="whitespace-nowrap px-6 py-5 text-[#5e6560]">
                  <div className="min-w-0">{col.render ? col.render(row) : row[col.key]}</div>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default CommonTable
