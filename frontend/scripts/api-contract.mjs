import { readFileSync, writeFileSync } from 'node:fs'

const source = new URL('../../docs/evidence/RH-020/openapi.json', import.meta.url)
const target = new URL('../src/api/generated.ts', import.meta.url)
const inventory = JSON.parse(readFileSync(new URL('../../docs/evidence/RH-020/endpoint-inventory.json', import.meta.url), 'utf8'))
const { paths, components } = JSON.parse(readFileSync(source, 'utf8'))
const output = ['// Generated from docs/evidence/RH-020/openapi.json. Run npm run contract:generate.']

const literal = (value) => JSON.stringify(value)
function dictionaryKeys(schema) {
  const { propertyNames, additionalProperties, properties, required } = schema
  if (!propertyNames && typeof additionalProperties !== 'object' && additionalProperties !== true) return
  const keys = propertyNames?.enum
  if (schema.type !== 'object' || properties || required || !additionalProperties || typeof additionalProperties !== 'object'
    || Object.keys(propertyNames ?? {}).length !== 1 || !Array.isArray(keys) || !keys.length
    || keys.some((key) => typeof key !== 'string') || new Set(keys).size !== keys.length) {
    throw new Error('Unsupported OpenAPI dictionary shape')
  }
  return keys
}

function type(schema) {
  if (schema.$ref) return `ApiSchemas[${literal(schema.$ref.split('/').at(-1))}]`
  if (schema.enum) return schema.enum.map(literal).join(' | ')
  if (Object.hasOwn(schema, 'const')) return literal(schema.const)
  if (schema.anyOf) return schema.anyOf.map(type).join(' | ')
  switch (schema.type) {
    case 'integer': case 'number': return 'number'
    case 'string': case 'boolean': case 'null': return schema.type
    case 'array': return `Array<${type(schema.items)}>`
    case 'object': {
      const keys = dictionaryKeys(schema)
      if (keys) return `Partial<Record<${keys.map(literal).join(' | ')}, ${type(schema.additionalProperties)}>>`
      return properties(Object.entries(schema.properties ?? {}).map(([key, value]) =>
        [key, (schema.required ?? []).includes(key), value]))
    }
    default: throw new Error(`Unsupported contract shape ${schema.type}`)
  }
}

function properties(fields) {
  return fields.length ? `{ ${fields.map(([key, required, value]) =>
    `${key}${required ? '' : '?'}: ${type(value)}`).join('; ')} }` : 'Record<string, never>'
}

function shape(schema) {
  if (schema.$ref) return ['ref', schema.$ref.split('/').at(-1)]
  if (schema.enum) return ['enum', schema.enum]
  if (Object.hasOwn(schema, 'const')) return ['enum', [schema.const]]
  if (schema.anyOf) return ['union', schema.anyOf.map(shape)]
  if (schema.type === 'array') return ['array', shape(schema.items)]
  if (schema.type === 'object') {
    const keys = dictionaryKeys(schema)
    if (keys) return ['dictionary', keys, shape(schema.additionalProperties)]
    return ['object', Object.entries(schema.properties ?? {}).map(([key, value]) =>
      [key, (schema.required ?? []).includes(key), shape(value)])]
  }
  return [schema.type]
}

const selected = Object.entries(paths)
  .filter(([path]) => path.startsWith('/api/v1/') && path !== '/api/v1/info')
  .flatMap(([path, methods]) => Object.entries(methods).map(([method, operation]) => ({ path, method, operation })))
const api = selected.map(({ path, method, operation }) => {
  const status = Number(Object.keys(operation.responses).find((code) => /^2\d\d$/.test(code)))
  const schema = operation.responses[status]?.content?.['application/json']?.schema
  if (!schema) throw new Error(`Missing success schema for ${path}`)
  const pathParams = operation.parameters?.filter((parameter) => parameter.in === 'path') ?? []
  const queryParams = operation.parameters?.filter((parameter) => parameter.in === 'query') ?? []
  const body = operation.requestBody?.content['application/json'].schema
  const paramType = (entries) => properties(entries.map((p) => [p.name, p.required, p.schema]))
  return {
    id: operation.operationId,
    statuses: Object.keys(operation.responses),
    requestType: [
      pathParams.length && `path: ${paramType(pathParams)}`,
      queryParams.length && `query?: ${paramType(queryParams)}`,
      body && `body${operation.requestBody.required ? '' : '?'}: ${type(body)}`,
    ].filter(Boolean).join('; '),
    result: type(schema),
    metadata: [method.toUpperCase(), path, status, shape(schema)],
    secured: Boolean(operation.security?.some((item) => 'BearerAuth' in item)),
  }
})
if (api.length !== 48 || api.filter(({ secured }) => secured).length !== 47 || inventory.product_operations !== 46
  || !Array.isArray(inventory.operations) || inventory.operations.length !== api.length
  || api.some(({ id, metadata: [method, path], statuses, secured }) => !inventory.operations.some((entry) =>
    entry.operation_id === id && entry.method === method && entry.path === path && entry.authenticated === secured
      && JSON.stringify(entry.statuses) === JSON.stringify(statuses)))) {
  throw new Error('Unexpected inventory of products or authentication operations')
}
output.push('', 'export type ApiSchemas = {')
for (const [key, schema] of Object.entries(components.schemas)) {
  output.push(`  ${key}: ${type(schema)}`)
}
output.push('}', '', 'export type ApiOperations = {')
for (const { id, requestType, result } of api) {
  output.push(`  ${id}: { input: ${requestType ? `{ ${requestType} }` : 'Record<string, never>'}; result: ${result} }`)
}
output.push('}', '', 'export const operations = {')
for (const { id, metadata } of api) output.push(`  ${id}: ${literal(metadata)},`)
output.push('} as const', '', 'export const schemas = {')
for (const [key, schema] of Object.entries(components.schemas)) output.push(`  ${key}: ${literal(shape(schema))},`)
output.push('} as const', '')
const content = output.join('\n')
if (process.argv.includes('--check')) {
  const checkedIn = readFileSync(target, 'utf8').replaceAll('\r\n', '\n')
  if (checkedIn !== content) throw new Error('Generated API contract differs. Run npm run contract:generate.')
  console.log('RH020_API operations=48 products=46 auth=2 protected=47 drift=0')
} else writeFileSync(target, content)
