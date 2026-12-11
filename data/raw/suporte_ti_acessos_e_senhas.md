---
doc_code: PROC-TI-004
title: Procedimento de Suporte de TI, Gestão de Acessos, Senhas e SLAs
department: Tecnologia da Informação
version: 4.0
updated_at: 2026-02-10
owner: Service Desk e Infraestrutura de TI
keywords: senha, reset de senha, mfa, autenticacao, vpn, chamado, sla, software, licenca, notebook, acesso, bloqueio, suporte ti
---

# Procedimento de Suporte de TI, Gestão de Acessos, Senhas e SLAs (PROC-TI-004)

## 1. Reset de Senha e Autenticação Multifator (MFA)
- A troca ou desbloqueio de senha do domínio corporativo (Microsoft Entra ID / SSO) pode ser feita de forma autônoma 24x7 pelo portal **senha.nexustech.internal**, utilizando o segundo fator de autenticação (Microsoft Authenticator).
- Caso o colaborador tenha perdido acesso ao aplicativo MFA (troca ou perda de celular), deve abrir um chamado de prioridade **P2 (Alto)** no portal **ServiceNow Nexus** ou ligar para o ramal **4000** (Service Desk). O re-provisionamento de MFA exige validação de identidade por videochamada com documento oficial com foto e é concluído em até **2 (duas) horas úteis**.
- Senhas corporativas devem ter no mínimo **14 caracteres**, combinando letras maiúsculas, minúsculas, números e símbolos, sem reutilização das últimas 10 senhas.

## 2. Acesso à VPN Corporativa e Solicitação de Softwares
- A VPN corporativa (GlobalProtect) é pré-instalada em todos os notebooks corporativos e utiliza login SSO + aprovação push no MFA.
- A instalação de novos softwares ou aquisição de licenças pagas (como IDEs, Figma, Power BI Pro ou ferramentas de IA) deve ser solicitada via catálogo do **ServiceNow Nexus > Solicitação de Software**, passando por aprovação do gestor de centro de custo e homologação de segurança da TI (SLA de **3 dias úteis** para softwares homologados e até **7 dias úteis** para novas avaliações de segurança).
- É proibido instalar softwares não homologados ou utilizar contas pessoais para armazenar código-fonte ou documentos da empresa.

## 3. Classificação de Chamados e Acordos de Nível de Serviço (SLA)
- **P1 — Crítico (SLA de 1ª resposta: 15 min | Resolução alvo: 4 horas)**: indisponibilidade total de sistemas críticos, falha generalizada de rede/VPN ou incidente de segurança ativa (perda/roubo de equipamento com dados corporativos).
- **P2 — Alto (SLA de 1ª resposta: 30 min | Resolução alvo: 8 horas úteis)**: colaborador totalmente impedido de trabalhar (falha de notebook, bloqueio de MFA, falha de acesso ao ERP).
- **P3 — Normal (SLA de 1ª resposta: 4 horas úteis | Resolução alvo: 2 dias úteis)**: lentidão pontual, solicitação de acesso a pastas/sistemas secundários, dúvidas operacionais de ferramentas.
- **P4 — Baixo (SLA de 1ª resposta: 8 horas úteis | Resolução alvo: 5 dias úteis)**: dúvidas gerais, melhorias cosméticas ou agendamentos de manutenção preventiva.

## 4. Perda, Roubo ou Danos a Equipamentos Corporativos
Em caso de perda, furto ou roubo de notebook ou celular corporativo, o colaborador deve **notificar imediatamente (em no máximo 2 horas)** o time de Segurança da Informação (CSIRT) e o Service Desk (ramal 4000 / e-mail `seguranca@nexustech.com.br`) para bloqueio remoto imediato (wipe via MDM Intune) e revogação de tokens SSO. O Boletim de Ocorrência deve ser anexado ao chamado em até 48 horas para emissão de equipamento reserva.
