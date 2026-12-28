// Everything the agent needs in Azure. All sign-in is through Entra: every
// service that can use keys has them switched off.
//
//   1. Traces      Log Analytics and Application Insights
//   2. Foundry     the account, two models and the project the agent runs in
//   3. Documents   storage, and the search service behind Foundry IQ
//   4. Container   the registry that holds the agent's image
//   5. Access      who may do what

@description('Region for every resource.')
param location string = resourceGroup().location

@description('Object ID of the test user, who gets the access of an ordinary engineer.')
param engineerId string

param chatModel string
param chatModelVersion string
param chatModelCapacity int
param embeddingModel string
param embeddingModelVersion string
param embeddingModelCapacity int
param modelSku string

var suffix = uniqueString(resourceGroup().id)

// The person who runs the deployment. Azure knows who that is, so nobody has to look it up.
var deployerId = deployer().objectId

// The two document containers. Everyone who can use the agent can read what is
// in 'shared'. Only people with a storage role can read what is in 'restricted'.
var containerNames = ['shared', 'restricted']

// ---------------------------------------------------------------- 1. Traces

resource workspace 'Microsoft.OperationalInsights/workspaces@2025-02-01' = {
  name: 'log-${suffix}'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

resource insights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'appi-${suffix}'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: workspace.id
    DisableLocalAuth: true
  }
}

// --------------------------------------------------------------- 2. Foundry

resource foundry 'Microsoft.CognitiveServices/accounts@2026-09-01' = {
  name: 'foundry-${suffix}'
  location: location
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    allowProjectManagement: true
    customSubDomainName: 'foundry-${suffix}'
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
  }
}

resource chatDeployment 'Microsoft.CognitiveServices/accounts/deployments@2026-09-01' = {
  parent: foundry
  name: chatModel
  sku: { name: modelSku, capacity: chatModelCapacity }
  properties: {
    model: { format: 'OpenAI', name: chatModel, version: chatModelVersion }
  }
}

resource embeddingDeployment 'Microsoft.CognitiveServices/accounts/deployments@2026-09-01' = {
  parent: foundry
  name: embeddingModel
  sku: { name: modelSku, capacity: embeddingModelCapacity }
  properties: {
    model: { format: 'OpenAI', name: embeddingModel, version: embeddingModelVersion }
  }
  // Foundry accepts one model deployment at a time.
  dependsOn: [chatDeployment]
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2026-09-01' = {
  parent: foundry
  name: 'agents'
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {
    displayName: 'Compliance agent'
  }
  dependsOn: [embeddingDeployment]
}

resource tracesConnection 'Microsoft.CognitiveServices/accounts/projects/connections@2026-09-01' = {
  parent: project
  name: 'application-insights'
  properties: {
    // The Foundry docs require this value, but the Bicep types don't list it yet.
    #disable-next-line BCP036
    authType: 'ProjectManagedIdentity'
    category: 'AppInsights'
    target: insights.id
    metadata: {
      ApiType: 'Azure'
      ResourceId: insights.id
      ApplicationInsightsConnectionString: insights.properties.ConnectionString
    }
  }
  dependsOn: [projectWritesTraces]
}

// ------------------------------------------------------------- 3. Documents

resource storage 'Microsoft.Storage/storageAccounts@2025-06-01' = {
  name: 'st${suffix}'
  location: location
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
  }

  resource blobs 'blobServices' = {
    name: 'default'

    resource containers 'containers' = [
      for name in containerNames: {
        name: name
      }
    ]
  }
}

resource search 'Microsoft.Search/searchServices@2025-05-01' = {
  name: 'srch-${suffix}'
  location: location
  sku: { name: 'basic' }
  identity: { type: 'SystemAssigned' }
  properties: {
    disableLocalAuth: true
    semanticSearch: 'free'
  }
}

// ------------------------------------------------------------- 4. Container

resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' = {
  name: 'cr${suffix}'
  location: location
  sku: { name: 'Basic' }
  properties: {
    adminUserEnabled: false
    policies: {
      // The Foundry project signs in to the registry with an Azure token.
      azureADAuthenticationAsArmPolicy: { status: 'enabled' }
    }
  }
}

// ---------------------------------------------------------------- 5. Access
//
// The agent's own identity isn't here, because it exists only after the agent
// is published. deploy.ps1 gives it access as its last step.

var roles = {
  acrPull: '7f951dda-4ed3-4680-a7ca-43fe172d538d'
  blobContributor: 'ba92f5b4-2d11-453d-a403-e96b0029c9fe'
  blobReader: '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1'
  foundryAgentConsumer: 'eed3b665-ab3a-47b6-8f48-c9382fb1dad6'
  foundryProjectManager: 'eadc314b-1a2d-4efa-be10-5d325db5065e'
  foundryUser: '53ca6127-db72-4b80-b1b0-d745d6d5456d'
  logReader: '73c42c96-874c-492b-b04d-ab87d138a893'
  metricsPublisher: '3913510d-42f4-4e42-8a64-420c390055eb'
  openAiUser: '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
  searchContributor: '7ca78c08-252a-4471-8644-bb5ff32d4ba0'
  searchDataContributor: '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
  searchDataReader: '1407120a-92aa-4202-b7e9-c0e197c71c8f'
}

// The engineer may talk to the agent, and nothing else.
resource engineerUsesAgent 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: project
  name: guid(project.id, engineerId, roles.foundryAgentConsumer)
  properties: {
    principalId: engineerId == deployerId ? fail('The engineer must be a different person from you.') : engineerId
    principalType: 'User'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.foundryAgentConsumer)
  }
}

// The deployer publishes the agent.
resource deployerPublishesAgent 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: project
  name: guid(project.id, deployerId, roles.foundryProjectManager)
  properties: {
    principalId: deployerId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.foundryProjectManager)
  }
}

// The deployer runs the evaluations. Scoring calls a model, and Foundry allows
// that only with a role on the whole account.
resource deployerRunsEvaluations 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: foundry
  name: guid(foundry.id, deployerId, roles.foundryUser)
  properties: {
    principalId: deployerId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.foundryUser)
  }
}

// The deployer uploads the documents. This also lets them read 'restricted'.
resource deployerWritesDocuments 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: storage
  name: guid(storage.id, deployerId, roles.blobContributor)
  properties: {
    principalId: deployerId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.blobContributor)
  }
}

// The deployer sets up Foundry IQ, and queries it from the tests.
resource deployerManagesSearch 'Microsoft.Authorization/roleAssignments@2022-04-01' = [
  for role in [roles.searchContributor, roles.searchDataContributor, roles.searchDataReader]: {
    scope: search
    name: guid(search.id, deployerId, role)
    properties: {
      principalId: deployerId
      roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', role)
    }
  }
]

// The deployer reads the traces.
resource deployerReadsTraces 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: workspace
  name: guid(workspace.id, deployerId, roles.logReader)
  properties: {
    principalId: deployerId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.logReader)
  }
}

// Search reads the documents, and calls the embedding model.
resource searchReadsDocuments 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: storage
  name: guid(storage.id, search.id, roles.blobReader)
  properties: {
    principalId: search.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.blobReader)
  }
}

resource searchUsesModels 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: foundry
  name: guid(foundry.id, search.id, roles.openAiUser)
  properties: {
    principalId: search.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.openAiUser)
  }
}

// The Foundry project pulls the agent's image, and writes traces.
resource projectPullsImage 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: registry
  name: guid(registry.id, project.id, roles.acrPull)
  properties: {
    principalId: project.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.acrPull)
  }
}

resource projectWritesTraces 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: insights
  name: guid(insights.id, project.id, roles.metricsPublisher)
  properties: {
    principalId: project.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.metricsPublisher)
  }
}

// ---------------------------------------------------------------- Results
// deploy.ps1 saves these in .env under the same names.

output PROJECT_ENDPOINT string = 'https://${foundry.name}.services.ai.azure.com/api/projects/${project.name}'
output OPENAI_ENDPOINT string = 'https://${foundry.name}.openai.azure.com'
output SEARCH_ENDPOINT string = 'https://${search.name}.search.windows.net'
output SEARCH_ID string = search.id
output STORAGE_ENDPOINT string = storage.properties.primaryEndpoints.blob
output STORAGE_ID string = storage.id
output REGISTRY string = registry.name
output INSIGHTS_ID string = insights.id
output WORKSPACE_ID string = workspace.properties.customerId
