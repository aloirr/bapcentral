#!/usr/bin/env bash
# Execução administrativa única. Nunca é chamado pelo GitHub Actions.
set -euo pipefail
export AWS_REGION=sa-east-1 AWS_DEFAULT_REGION=sa-east-1 AWS_PAGER=""
cd "$(dirname "$0")"
test "$(aws sts get-caller-identity --query Account --output text)" = 883332786767
aws iam get-open-id-connect-provider \
  --open-id-connect-provider-arn arn:aws:iam::883332786767:oidc-provider/token.actions.githubusercontent.com \
  --output json | jq -e '.ClientIDList | index("sts.amazonaws.com") != null' >/dev/null
ip=$(aws lightsail get-static-ip --static-ip-name macuxi-bap-ip --output json |
  jq -er '.staticIp | select(.attachedTo=="macuxi-bap" and .isAttached) | .ipAddress')
arn=$(aws lightsail get-instance --instance-name macuxi-bap --output json |
  jq -er --arg ip "$ip" '.instance | select(.name=="macuxi-bap" and .state.name=="running"
    and .isStaticIp and .publicIpAddress==$ip and .username=="ubuntu") | .arn')
[[ $arn =~ ^arn:aws:lightsail:sa-east-1:883332786767:Instance/[0-9a-fA-F-]{36}$ ]]
aws cloudformation validate-template --template-body file://oidc.json >/dev/null
aws cloudformation deploy --stack-name macuxi-bap-oidc --template-file oidc.json \
  --parameter-overrides "Instancia=$arn" --capabilities CAPABILITY_NAMED_IAM --no-fail-on-empty-changeset
test "$(aws iam get-role --role-name macuxi-bap-lightsail --query Role.Arn --output text)" = arn:aws:iam::883332786767:role/macuxi-bap-lightsail
echo "Função conferida. A validação OIDC exige uma execução do GitHub Actions."
