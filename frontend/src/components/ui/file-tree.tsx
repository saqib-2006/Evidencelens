import type { ReactNode } from "react"

export type TreeViewElement = {
  id: string
  name: string
  title?: string
  children?: TreeViewElement[]
}

function Branch({ item }: { item: TreeViewElement }) {
  return (
    <li>
      {item.children ? (
        <details>
          <summary title={item.title || item.name}>{item.name}</summary>
          <Tree elements={item.children} />
        </details>
      ) : <span title={item.title || item.name}>{item.name}</span>}
    </li>
  )
}

export function Tree({ elements }: { elements: TreeViewElement[] }) {
  return <ul className="file-tree">{elements.map(item => <Branch key={item.id} item={item} />)}</ul>
}
