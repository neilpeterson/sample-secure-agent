// The MCP server, which runs as a container on Azure Container Apps. deploy.ps1
// deploys this after main.bicep, once the server's image is built.

@description('Region where the server runs. It must be the toolsLocation of main.bicep.')
param toolsLocation string = resourceGroup().location

@description('The image to run, such as tools:20260101120000.')
param image string

@description('The client ID of your app registration. The server accepts only tokens made for it.')
param toolsAppId string

var suffix = uniqueString(resourceGroup().id)
var toolsSuffix = uniqueString(resourceGroup().id, toolsLocation)

resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' existing = {
  name: 'cr${suffix}'
}

resource storage 'Microsoft.Storage/storageAccounts@2025-06-01' existing = {
  name: 'st${suffix}'
}

resource insights 'Microsoft.Insights/components@2020-02-02' existing = {
  name: 'appi-${suffix}'
}

resource serviceLogs 'Microsoft.OperationalInsights/workspaces@2025-02-01' existing = {
  name: 'log-services-${suffix}'
}

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' existing = {
  name: 'id-tools-${suffix}'
}

resource environment 'Microsoft.App/managedEnvironments@2025-01-01' existing = {
  name: 'cae-${toolsSuffix}'
}

resource server 'Microsoft.App/containerApps@2025-01-01' = {
  name: 'tools-${toolsSuffix}'
  location: toolsLocation
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${identity.id}': {} }
  }
  properties: {
    environmentId: environment.id
    configuration: {
      // Anyone on the internet can reach this address, because Foundry has to. The
      // server refuses every call without a valid token.
      ingress: { external: true, targetPort: 8080, allowInsecure: false }
      registries: [{ server: registry.properties.loginServer, identity: identity.id }]
    }
    template: {
      containers: [
        {
          name: 'server'
          image: '${registry.properties.loginServer}/${image}'
          resources: { cpu: json('0.25'), memory: '0.5Gi' }
          // Addresses and names only. There is no secret here.
          env: [
            { name: 'AZURE_CLIENT_ID', value: identity.properties.clientId }
            { name: 'AZURE_TENANT_ID', value: tenant().tenantId }
            { name: 'TOOLS_APP_ID', value: toolsAppId }
            { name: 'TABLE_ENDPOINT', value: storage.properties.primaryEndpoints.table }
            { name: 'SERVICE_LOGS_WORKSPACE_ID', value: serviceLogs.properties.customerId }
            { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING', value: insights.properties.ConnectionString }
            { name: 'OTEL_SERVICE_NAME', value: 'compliance-tools' }
          ]
        }
      ]
      // Always one copy, so that the first question of the day doesn't wait for a start.
      scale: { minReplicas: 1, maxReplicas: 1 }
    }
  }
}

output TOOLS_URL string = 'https://${server.properties.configuration.ingress.fqdn}'
