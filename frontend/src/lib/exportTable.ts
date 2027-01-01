/** Export a table as Excel or PDF in the browser (owner 2026-12-17: "select a date and export as Excel and PDF").
 *  Excel: SpreadsheetML 2003 (.xls) - opens in Excel and LibreOffice with no library.
 *  PDF: a print view of the table; the browser's print dialog saves it as PDF ("Save as PDF"). */
const esc = (s: unknown) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

export function exportExcel(file: string, sheet: string, headers: string[], rows: (string | number | null | undefined)[][]) {
  const row = (cells: (string | number | null | undefined)[], head = false) => '<Row>' + cells.map(c =>
    `<Cell${head ? ' ss:StyleID="h"' : ''}><Data ss:Type="${typeof c === 'number' ? 'Number' : 'String'}">${esc(c)}</Data></Cell>`).join('') + '</Row>'
  const xml = '<?xml version="1.0"?><?mso-application progid="Excel.Sheet"?>' +
    '<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">' +
    '<Styles><Style ss:ID="h"><Font ss:Bold="1"/></Style></Styles>' +
    `<Worksheet ss:Name="${esc(sheet.slice(0, 31))}"><Table>` + row(headers, true) + rows.map(r => row(r)).join('') +
    '</Table></Worksheet></Workbook>'
  const url = URL.createObjectURL(new Blob([xml], { type: 'application/vnd.ms-excel' }))
  const a = document.createElement('a')
  a.href = url
  a.download = file.endsWith('.xls') ? file : `${file}.xls`
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 2000)
}

export function exportPdf(title: string, subtitle: string, headers: string[], rows: (string | number | null | undefined)[][]) {
  const w = window.open('', '_blank')
  if (!w) throw new Error('The browser blocked the print window - allow pop-ups for this site.')
  w.document.write(`<!DOCTYPE html><html><head><meta charset="utf-8"><title>${esc(title)}</title><style>
    body{font-family:Arial,sans-serif;margin:24px;color:#14213D} h1{font-size:20px;margin:0 0 4px} p{margin:0 0 14px;color:#4A5568;font-size:12px}
    table{border-collapse:collapse;width:100%;font-size:11px} th,td{border:1px solid #CBD2DC;padding:5px 7px;text-align:left;vertical-align:top}
    th{background:#EEF2F8} tr:nth-child(even) td{background:#F8FAFC} @page{size:landscape;margin:12mm}
  </style></head><body><h1>${esc(title)}</h1><p>${esc(subtitle)}</p><table><thead><tr>${headers.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>` +
    rows.map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('') +
    `</tbody></table><script>window.onload=function(){window.print()}</script></body></html>`)
  w.document.close()
}
