# cnp-azuredevops-libraries
Reusable pipeline components for CNP Azure DevOps pipelines

## Terraform workflow templates

The template files below contain steps to add Terraform Init/Plan/Apply/Destroy tasks to a pipeline.

    ├── scripts
    ├── steps
    │   └── terraform-precheck.yaml             # Precheck stage tasks
    │   └── terraform.yaml                      # Terraform plan and apply stage tasks
    ├── tasks
    ├── vars

### Reusing templates:
1. Create the [required folder structure](#required-terraform-folder-structure) in your repository
2. Add the cnp-azure-devops-libraries repository resource as below

   ```yaml

   resources:
     repositories:
     - repository: cnp-azuredevops-libraries
       type: github
       ref: refs/heads/master
       name: hmcts/cnp-azuredevops-libraries
       endpoint: 'hmcts (1)'

   ```
3. Use the vars/input-variables.yaml template to add the common variables to your pipeline.

   Make sure you use the correct syntax when declaring a mixture of regular variables and templates, like below.

   Syntax example
   ```yaml
   variables:
     # a regular variable
     - name: myvariable
       value: myvalue
     # a variable group
     - group: myvariablegroup
     # a reference to a variable template
     - template: myvariabletemplate.yml
   ```
   Full example
   ```yaml
   variables:
     - name: timeoutInMinutes
       value: 60
     - name: agentPool
       value: ubuntu-latest
     - name: build
       value: $(Build.BuildNumber)
     - name: product
       value: cft-platform
     - name: terraformInitSubscription
       value: b8d29n39-8007-49m0-95b8-3c8691e90kb
     - template: vars/input-variables.yaml@cnp-azuredevops-libraries
   ```

   [More information on the correct syntax when using regular variables, variables groups and templates.](https://docs.microsoft.com/en-us/azure/devops/pipelines/process/variables?view=azure-devops&tabs=yaml%2Cbatch#specify-variables)

4. Add the terraform-precheck.yaml template to a `Precheck` stage
5. Add the terraform.yaml template to a `TerraformPlanApply` stage
   > see [Example refactored pipeline](https://github.com/hmcts/azure-platform-terraform/blob/master/azure_pipeline.yaml)
6. First time pipeline run:
   * Run build with the Terraform plan option. State file will be created in new location
   * Copy state file from old location to overwrite new state file
   * Run build with Terraform plan to confirm plan reflects migrated state file
7. Run pipeline with plan/apply option as required

### State file:
* In storage accounts in the `HMCTS-CONTROL` subscription
* Storage account name derived from the resources subscription id as below:
  >'c' + '1st-8th character of subscription id' + '25th-36th character of subscription id' + 'sa'
  _e.g. 'cb72ab7b703b0f2c6a1bbsa'_
* Stored in the 'subscription-tfstate' storage container in the folder path derived as below:
  >'location/product/build repo name/environment/component name/terraform.tfstate'
  _e.g. 'UK South/cft-platform/azure-platform-terraform/sbox/shutter/terraform.tfstate'_

### Required terraform folder structure:
Template requires the below folder structure for the build repository.

    Repo
    ├── components
    │   └── <a> (e.g. network)                             # group of .tf files
    │   │       └── .terraform-version (symlink)           # link to .terraform-version at root level (for local testing)
    │   │       │                                            command: ln -s ../../.terraform-version .terraform-version
    │   │       └── *.tf
    │   └── <n>
    ├── environments                                       # Environment specific .tfvars files
    │   └── <env>
    │   │    └── *.tfvars
    ├── azure_pipeline.yaml
    ├── .terraform-version                                 # terraform version (read by tfenv)

### Multiple regions

Some repositories have separate `tfvars` files based on region i.e. `UK South` or `UK West` and having all enviroment
variables in a single `tfvars` file may not meet the requirement.
If you need to use a different set of variables for your build then you can pass the `multiRegion` parameter and
set this as `true`, the default is `false`.

Using multiple region support requires the below environments folder structure for the build repository.

    Repo
    ├── environments                                       # Environment specific .tfvars files
    │   └── <env>
    │   │    └── <location>.tfvars                         # Region specific tfvars file without spaces e.g. prod-ukwest.tfvars

With this a different variable file will be used. An example can be found in the [hub-panorama repo](https://github.com/hmcts/hub-panorama-terraform).

### tfvars file location

Some repositories do not have the `tfvars` file in the standard location, or do not need `tfvars` file at all. In such cases, the `tfVarsFile` option can be used to specify this

#### a) Custom location of `tfvars` file
If `tfvars` file is in a non-standard location, the `tfVarsFile` option can be used to specify the full path of the `tfvars` file, as shown below
```yaml
tfVarsFile: "$(System.DefaultWorkingDirectory)/$(buildRepoSuffix)/environments/network/${{ parameters.env }}.tfvars"
```
> see [example in aks-cft-deploy repo](https://github.com/hmcts/aks-cft-deploy/blob/main/azure-pipelines.yml)

#### b) No `tfvars` file
If the component does not need a `tfvars` file, then a special `NULL` string (all caps) can be specified for  `tfVarsFile`, as shown below.
```yaml
tfVarsFile: NULL
```
Note: This is different from the terraform reserved word `null` and is essentially a special string to indicate that no `tfvars` file is needed.

> see [example in aks-cft-deploy repo](https://github.com/hmcts/aks-cft-deploy/blob/main/azure-pipelines.yml)

### Override components directory

In a monorepo, it may be needed to override the components folder if there's multiple applications that are built from the same repository. You can pass the `baseDirectory` option to specify the location of the components folder.
```yaml
baseDirectory: "terraform/network/components"
```

### Passing environment variables to terraform template:

You can pass environment variables directly to terraform tasks (plan, apply, destroy)
Which then can be used as variable within terraform code as shown in below example:

```yaml
- template: steps/terraform.yaml@cnp-azuredevops-libraries
  parameters:
    overrideAction: ${{ parameters.overrideAction }}
    environment: ${{ deployment.environment }}
    component: ${{ deployment.component }}
    serviceConnection: ${{ deployment.service_connection }}
    terraformInitSubscription: ${{ variables.terraformInitSubscription }}
    product: ${{ variables.product }}
    terraformEnvironmentVariables:
      TF_VAR_foo: $(bar)
```
In terraform you can then reference this variable as `var.foo`

### Terraform module branch check

The Terraform nagger scans the repository's `.tf` files (excluding `.terraform`)
for modules pinned to a deprecated branch listed under `terraform_modules` in
`cnp-deprecation-map/nagger-versions.yaml`, matching the Jenkins nagger. Until
`date_deadline` it logs a warning; after it the pipeline fails. `pattern` may be
a list or `|`-separated branch names, and `version` is the ref teams should use instead.

```yaml
terraform_modules:
  cnp-module-key-vault:
    pattern: "DTSPO-31965/remove-jenkins-ptl-access"
    version: "master"
    date_deadline: "2026-12-01"
```

### Service connection deprecation check

The Terraform template checks the `serviceConnection` and, when different, the
`backendServiceConnection` against the static `service_connections` policy in
`cnp-deprecation-map/nagger-versions.yaml`. The nagger reads this file at
runtime and does not modify it. Map keys are policy identifiers, not Azure
DevOps service connection names; policies are selected by the current identity
type. Only one policy may match a given identity type. Each entry specifies
the legacy identity type, deadline, and explicit `replacements` grouped by Azure
DevOps project and old connection name. For example:

```yaml
service_connections:
  legacy-service-connection:
    identity_type: ServicePrincipal
    date_deadline: "2026-11-30"
    replacements:
      CNP:
        OPS-APPROVAL-GATE-DEV-ENVS: DTS-DEV-CFT-WIF
      PlatformOperations:
        OPS-APPROVAL-GATE-DEV-ENVS: DTS-DEV-WIF
        azurerm-sandbox: DCD-CFT-Sandbox-WIF
```

The current project (`SYSTEM_TEAMPROJECT`) and connection name are matched
case-insensitively. A missing project or connection mapping is logged and skipped;
there is no suffix fallback. Duplicate project/connection names (including
case-only differences) and malformed mappings fail explicitly. The mapping
covers the CNP section of the [service connection replacement table](https://hmcts.atlassian.net/wiki/spaces/DTSPO/pages/362971462);
Crime is out of scope. Update the policy and nagger together when migrating
from the old `replacement_name_suffix` schema.
The map is the source of truth for replacement availability. A mapped legacy
connection warns or fails without querying Azure DevOps for its replacement or
reading the replacement's managed identity. No endpoint Reader grants,
`System.AccessToken`, or permission to read other Entra principals are needed.
Only the currently authenticated identity is inspected to select the policy.
A mapped replacement already using a managed identity logs that no action is
required; its display-name suffix is not validated.

Slack notices use the GitHub-author-to-Slack-user mapping from
`hmcts/github-slack-user-mappings`, matching the existing Terraform nagger;
no Slack recipient is configured in the deprecation map. The reusable checker
has a `slackNotificationsEnabled` string parameter (default `'true'`) so Slack
delivery can be disabled for testing without disabling pipeline warnings or
deadline enforcement. The checker also accepts a `deprecationMapRef` parameter;
its current default points to `master`.

Before the deadline, matching deprecated service principals generate a
pipeline warning and a Slack message; after the deadline, they fail the
pipeline. Current-identity authentication or lookup errors fail the check
rather than being treated as a successful migration.
### Filtered Terraform plan output

The Terraform step prints a filtered console summary after the plan task in plan-only jobs. It hides
tag-only resource updates while leaving Terraform's plan and apply behavior unchanged. The summary
is skipped in explicit apply jobs and auto-triggered apply jobs. If planning fails but leaves a plan
file, the summary still runs; it skips cleanly when no plan file was produced. It is informational
rather than a gate on the pipeline.

This console summary is independent of `publishPlanResults`; that parameter controls whether the
pipeline posts plan comments to GitHub or uploads plan JSON for the viewer workflow below.

### Using tfcmt and tfplan-viewer functions with Terraform

By default, the pipeline will use a tool called tfcmt to post comments on pull requests with the output of the terraform plan command at each stage.

If your pipeline has many stages and your pull requests are clogged with comments, you can optionally enable functionality to use the tfplan-viewer app to view the entire terraform plan in a single pane of glass.

To enable this, add the following values to your pipeline:

```
  - stage: Analyse_plans
    displayName: "Analyse terraform plan"
    condition: and(eq('${{ variables.finalAction }}', 'Plan'), succeededOrFailed())
    dependsOn:
      - ${{ each component in parameters.environment_components }}:
        - ${{ if eq(component.environment, 'stg') }}:
          - aat_global
        - ${{ if eq(component.environment, 'test') }}:
          - perftest_global
        - ${{ if and(ne(component.environment, 'stg'), ne(component.environment, 'test')) }}:
          - ${{ component.environment }}_global
    jobs:
      - job: AnalysePlans
        steps:
          - template: steps/terraform-plan-analyse.yaml@cnp-azuredevops-libraries
            parameters:
              serviceConnection: DTS-CFTPTL-INTSVC
```

To also disable the tfcmt functionality, pass the `publishPlanResults` parameter to the terraform.yaml with a value of `false`
