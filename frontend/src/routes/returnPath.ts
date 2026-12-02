import type { Role } from '../i18n/tr'
import { canVisit, matchNavigation, navigation } from './navigation'
import { parseId } from '../utils/identifier'

export function safeReturnPath(value: unknown, roles?: readonly Role[]): string {
  if (typeof value !== 'string' || !/^\/[a-z0-9-]+(?:\/[1-9][0-9]{0,18})?$/.test(value)) {
    return navigation.dashboard.path
  }
  const route = matchNavigation(value)
  if (!route || (roles && !canVisit(route, roles))) return navigation.dashboard.path
  if (route.path !== value && !parseId(value.split('/').at(-1))) return navigation.dashboard.path
  return value
}
