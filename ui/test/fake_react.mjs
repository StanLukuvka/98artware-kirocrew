// A tiny stand-in for React, enough to run the page's components under node and read what they draw.
// It supports function components, fragments and the hooks the page uses. It is a test tool only.

export const Fragment = Symbol("Fragment")

export function createFake() {
  let current = null
  let onChange = () => {}
  const pendingEffects = []

  function createElement(type, props, ...children) {
    const own = { ...(props || {}) }
    if (children.length === 1) own.children = children[0]
    else if (children.length > 1) own.children = children
    const key = own.key === undefined ? null : own.key
    delete own.key
    return { $$element: true, type, props: own, key }
  }

  const slot = () => {
    const inst = current
    const index = inst.cursor++
    return [inst, index]
  }

  function useState(initial) {
    const [inst, index] = slot()
    if (!(index in inst.hooks)) {
      inst.hooks[index] = { value: typeof initial === "function" ? initial() : initial }
      inst.hooks[index].set = (next) => {
        const hook = inst.hooks[index]
        const value = typeof next === "function" ? next(hook.value) : next
        if (!Object.is(value, hook.value)) {
          hook.value = value
          onChange()
        }
      }
    }
    return [inst.hooks[index].value, inst.hooks[index].set]
  }

  function useReducer(reducer, initial) {
    const [inst, index] = slot()
    if (!(index in inst.hooks)) {
      inst.hooks[index] = { value: initial }
      inst.hooks[index].dispatch = (action) => {
        const hook = inst.hooks[index]
        const value = reducer(hook.value, action)
        if (!Object.is(value, hook.value)) {
          hook.value = value
          onChange()
        }
      }
    }
    return [inst.hooks[index].value, inst.hooks[index].dispatch]
  }

  function useRef(initial) {
    const [inst, index] = slot()
    if (!(index in inst.hooks)) inst.hooks[index] = { value: { current: initial } }
    return inst.hooks[index].value
  }

  const same = (a, b) => a && b && a.length === b.length && a.every((v, i) => Object.is(v, b[i]))

  function useMemo(factory, deps) {
    const [inst, index] = slot()
    const hook = inst.hooks[index]
    if (!hook || !same(hook.deps, deps)) inst.hooks[index] = { value: factory(), deps }
    return inst.hooks[index].value
  }

  const useCallback = (fn, deps) => useMemo(() => fn, deps)

  function useEffect(effect, deps) {
    const [inst, index] = slot()
    const hook = inst.hooks[index]
    if (!hook || !deps || !same(hook.deps, deps)) {
      const next = { deps, cleanup: hook ? hook.cleanup : undefined }
      inst.hooks[index] = next
      pendingEffects.push(() => {
        if (typeof next.cleanup === "function") next.cleanup()
        next.cleanup = effect()
      })
    }
  }

  const React = {
    createElement,
    Fragment,
    useState,
    useReducer,
    useRef,
    useMemo,
    useCallback,
    useEffect,
  }

  // ---- rendering

  const instances = new Map()

  function expand(node, path) {
    if (node === null || node === undefined || node === false || node === true) return []
    if (typeof node === "string" || typeof node === "number") return [{ text: String(node) }]
    if (Array.isArray(node)) return node.flatMap((child, i) => expand(child, `${path}/${child && child.key !== null && child.key !== undefined ? child.key : i}`))
    if (node.type === Fragment) return expand(node.props.children, path)
    if (typeof node.type === "function") {
      const id = `${path}:${node.type.name}`
      let inst = instances.get(id)
      if (!inst) {
        inst = { hooks: [], cursor: 0 }
        instances.set(id, inst)
      }
      inst.cursor = 0
      const previous = current
      current = inst
      let output
      try {
        output = node.type(node.props)
      } finally {
        current = previous
      }
      inst.seen = true
      return expand(output, id)
    }
    const kids = expand(node.props.children, path)
    return [{ tag: node.type, props: node.props, children: kids }]
  }

  function mount(element, { rounds = 40 } = {}) {
    let dirty = true
    let tree = []
    onChange = () => {
      dirty = true
    }
    const root = {
      tree: () => tree,
      async flush() {
        for (let i = 0; i < rounds; i += 1) {
          if (dirty) {
            dirty = false
            for (const inst of instances.values()) inst.seen = false
            tree = expand(element, "root")
            for (const [id, inst] of [...instances]) {
              if (!inst.seen) {
                for (const hook of inst.hooks) if (hook && typeof hook.cleanup === "function") hook.cleanup()
                instances.delete(id)
              }
            }
            while (pendingEffects.length) pendingEffects.shift()()
          }
          await new Promise((resolve) => setTimeout(resolve, 5))
          if (!dirty && !pendingEffects.length && i > 3) break
        }
      },
      unmount() {
        for (const inst of instances.values()) {
          for (const hook of inst.hooks) if (hook && typeof hook.cleanup === "function") hook.cleanup()
        }
        instances.clear()
      },
      all: (predicate) => findAll(tree, predicate),
      text: () => textOf(tree),
      button: (label) => findAll(tree, (n) => n.tag === "button" && textOf(n.children).trim() === label),
    }
    return root
  }

  return { React, mount }
}

export function findAll(nodes, predicate, found = []) {
  for (const node of Array.isArray(nodes) ? nodes : [nodes]) {
    if (!node || node.text !== undefined) continue
    if (predicate(node)) found.push(node)
    findAll(node.children || [], predicate, found)
  }
  return found
}

export function textOf(nodes) {
  return (Array.isArray(nodes) ? nodes : [nodes])
    .map((node) => (node.text !== undefined ? node.text : textOf(node.children || [])))
    .join(" ")
    .replace(/\s+/g, " ")
}
