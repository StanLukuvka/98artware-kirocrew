// React and the Crew SDK come from the host's import map (window.__kirocrew_modules), never from npm.
const modules = (typeof window !== "undefined" && window.__kirocrew_modules) || {}

export const React = modules.react
export const sdk = modules["@kirocrew/app-sdk"]

export const h = (...args) => React.createElement(...args)

export const useAppApi = () => sdk.useAppApi()
export const useAppInfo = () => sdk.useAppInfo()
export const useNotify = () => sdk.useNotify()
export const useNavigate = () => sdk.useNavigate()
// Crew's chat launcher, or null when this Crew has none (an older host): the caller hides its button.
export const useChatLauncher = () => (sdk && typeof sdk.useChatLauncher === "function" ? sdk.useChatLauncher() : null)
