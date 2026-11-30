# SIMULAÇÃO APROVADA

Aprovada em 30/11/2026, ~09h05 de Manaus, com a resposta "D1 sim" (desconto comercial total com 1 casa do número cheio, 15,1%), repassada pelo gerente sênior.

Código da correção: branch `modulo-farois/T-0048-desconto-uma-casa`, head b6902c1dda23e9f8bb1032d3cba75a132e9b18ce (`painel_diretor.desconto_total_cheio`).

# T-0048 — simulação: Desconto comercial do Painel do Diretor

Cartão no modelo RRM, tamanho real (480 px x 1,25 de escala, letra maior do painel), dados fictícios (AM, PA, MA; sem dado pessoal).

- `desconto_antes.png` (origin/main): total "15,0%". O Diretor relia o "15%" já arredondado do cartão do Saldo.
- `desconto_depois.png` (correção): total "15,1%", vindo do número cheio do Saldo "Pedido a pedido".

Só o número grande (e o anel, 99% em vez de 100%) muda. Barras por estado iguais nas duas.

Conta (RN-GER-006): total = Σ DESC. COMERCIAL ÷ Σ VLR TABELA do mês.
- AM 62.000 ÷ 400.000 = 15,5% · PA 43.500 ÷ 300.000 = 14,5% · MA 15.500 ÷ 100.000 = 15,5%
- Total: 121.000 ÷ 800.000 = 15,125% → "15,1%" (antes: 15% → "15,0%").
- Valor × regra: barra de cada estado = a mesma conta por filial da nota.
