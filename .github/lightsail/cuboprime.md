# Cubo Prime na macuxi-bap (T-0092)

A operação manual `cuboprime-implantar` prepara a primeira instalação interna do Cubo Prime 1.0.4. O servidor responde só em `127.0.0.1:3286`. O destino público previsto é `cuboprime.macuxifdv.com.br`. O fluxo preserva os demais serviços e não muda proxy, TLS ou DNS. A operação recusa substituir uma instalação anterior.

### Antes da execução

1. Obter CI verde e aprovação nominal do merge de governança. Conferir a main resultante e obter autorização específica para a execução, inclusive o SSH temporário /32. Verificar o histórico da VM, disponibilidade de memória e da porta, cópias recuperáveis e janela de manutenção.
2. Conferir a [revisão de origem do jogo](https://github.com/aloirr/cuboprime/pull/3) e a assinatura do APK. O manifesto em `cuboprime.sh` fixa a revisão de origem, versão, nome e SHA-256 do pacote. A chave pública Ed25519 e a assinatura de uso único foram geradas durante a preparação, sem reutilizar a chave Android. A aprovação da revisão do BAP deve conferir a procedência do pacote e a soma independente. A assinatura sozinha não identifica o titular.
3. Após autorização de distribuição, disponibilizar o arquivo exato `cuboprime-vm.tar.gz` na release pública `aloirr/cuboprime` v1.0.4. O executor confere o pacote antes de abrir o SSH. A VM repete a conferência. Se a release não existir ou o arquivo for diferente, a operação deve parar. A entrega contém aplicação e APK, sem usuários, salas ou chaves privadas.
4. Confirmar em janela autorizada o Node 24 em `/usr/bin/node`, conta de serviço dedicada sem login `cuboprime` com apenas o grupo homônimo e o banco importado conforme o [guia do jogo](https://github.com/aloirr/cuboprime/blob/34552e3959052a646943356c687aa1fb31114a21489e034732d58c62e10209db/servidor/README.md). A pasta `/var/lib/cuboprime` (0700) e o arquivo `salas.sqlite` (0600) devem pertencer à conta e ao grupo. O instalador não provisiona dependências globais, não lê dados de outros projetos nem inicializa uma base vazia.
5. Exportar todas as salas com escritas suspensas, verificar contagem e integridade e reconciliar clientes antigos. Interromper se houver registros truncados. Não enviar a exportação ao GitHub, aos inputs do fluxo ou aos logs.

### Execução autorizada e recuo

Usar `bap-vm.yml` na main da BAP Central, com operação `cuboprime-implantar`, SSH marcado e todos os demais campos vazios ou desmarcados. OIDC, IP temporário, identidade do titular, conferência da chave de host e fechamento continuam sob o fluxo do BAP. Confirmar o fechamento no resultado final do job.

A instalação só habilita o serviço depois de conferir processo, porta, saúde, página, cliente online e SHA-256 do APK. Em falha na primeira ativação, o instalador tenta remover somente a unidade e o diretório criados nesta execução. Preserva o banco. Se houver interrupção, conferir o estado antes de tentar novamente. Depois de uma instalação bem-sucedida, qualquer recuo precisa de janela aprovada, com parada exclusiva de `cuboprime.service` e reconciliação de escritas antes de restaurar o tráfego.

O corte público fica em etapa própria. Validar o virtual host exclusivo, HTTPS, três aparelhos e a atualização dos clientes antes de desativar a origem anterior.

### Teste local

Na raiz do repositório, com o arquivo da entrega já conferido, use um caminho absoluto.

```bash
export CUBO_PACOTE=/caminho/cuboprime-vm.tar.gz
bash .github/lightsail/teste-cuboprime.sh
bash .github/lightsail/teste.sh
```

O primeiro teste usa serviços simulados e testa assinatura, adulteração, conflito de porta, falha ao iniciar, APK inválido, sucesso e recusa de reinstalação. O segundo simula transporte e fechamento do SSH. Sem `CUBO_PACOTE`, mantém os testes de rejeição e omite os dois casos que transferem a entrega real.
