-- The PDF cannot draw Mermaid; the report repeats the same diagram as plain text right below it.
function CodeBlock(el)
  if el.classes:includes("mermaid") then return {} end
end

-- Inside tables, inline code (file paths, field names) gets no spaces to break at and spills into the next column.
-- \path from xurl breaks anywhere and keeps the monospace look. Text with LaTeX-special braces or backslashes is left alone.
local function breakable(el)
  if el.text:find("[{}\\%%#]") then return nil end
  return pandoc.RawInline("latex", "\\path{" .. el.text .. "}")
end

-- Long identifiers written as plain text (e.g. tfidf_trained_on_development_labels) have the same problem.
local function breakable_str(el)
  if ((#el.text > 16 and el.text:find("[_/]")) or #el.text > 30) and not el.text:find("[{}\\%%#$&^~]") then
    return pandoc.RawInline("latex", "\\path{" .. el.text .. "}")
  end
  return nil
end

-- With the Mermaid picture dropped, the sentence introducing "the same diagram" would point at nothing.
function Para(el)
  if pandoc.utils.stringify(el):match("^The same diagram in plain text") then
    return pandoc.Para({ pandoc.Str("The pipeline, stage by stage:") })
  end
end

-- Applied everywhere: long paths in running text overflow the right margin the same way.
Code = breakable
Str = breakable_str
