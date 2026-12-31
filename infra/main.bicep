// Everything tollcheck needs on Azure: a Data Lake, and a job that runs weekly.
// The job signs in with its own identity, so there are no keys or passwords.

param location string = resourceGroup().location

@description('Image to run. A commit tag keeps a deployment repeatable.')
param image string = 'ghcr.io/arman-chaudhury/tollcheck:latest'

@description('Optional: your own user id, so you can read the results.')
param viewerId string = ''

var suffix = uniqueString(resourceGroup().id)
var blobDataContributor = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'ba92f5b4-2d11-453d-a403-e96b0029c9fe')
var blobDataReader = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1')

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'tollcheck${take(suffix, 10)}'
  location: location
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    isHnsEnabled: true // this is what makes it a Data Lake
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
  }

  resource blobs 'blobServices' = {
    name: 'default'

    resource tolls 'containers' = {
      name: 'tolls'
    }
  }
}

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: 'tollcheck-logs'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
    workspaceCapping: { dailyQuotaGb: json('0.1') } // a cost limit; a run logs a few KB
  }
}

resource environment 'Microsoft.App/managedEnvironments@2026-07-01' = {
  name: 'tollcheck-env'
  location: location
  properties: {
    // Azure now defaults to 'Express', which cannot run scheduled jobs.
    environmentMode: 'WorkloadProfiles'
    workloadProfiles: [{ name: 'Consumption', workloadProfileType: 'Consumption' }] // pay per use, no base fee
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

resource job 'Microsoft.App/jobs@2026-07-01' = {
  name: 'tollcheck-sync'
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {
    environmentId: environment.id
    configuration: {
      triggerType: 'Schedule'
      scheduleTriggerConfig: { cronExpression: '0 10 * * 1' } // Mondays, 10:00 UTC
      replicaTimeout: 1800
      replicaRetryLimit: 1
    }
    template: {
      containers: [
        {
          name: 'sync'
          image: image
          args: [
            'sync'
            '--lake', '${storage.properties.primaryEndpoints.blob}tolls'
            '--recent', '30'
            '--compare', '2024-03-01', '2024-03-31'
          ]
          resources: { cpu: json('0.5'), memory: '1Gi' }
        }
      ]
    }
  }
}

resource jobCanWrite 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: storage
  name: guid(storage.id, job.id, blobDataContributor)
  properties: {
    principalId: job.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: blobDataContributor
  }
}

resource viewerCanRead 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(viewerId)) {
  scope: storage
  name: guid(storage.id, viewerId, blobDataReader)
  properties: {
    principalId: viewerId
    principalType: 'User'
    roleDefinitionId: blobDataReader
  }
}

output lake string = '${storage.properties.primaryEndpoints.blob}tolls'
output jobName string = job.name
