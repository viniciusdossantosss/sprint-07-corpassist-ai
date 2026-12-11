---
doc_code: POL-SEC-005
title: Política de Segurança da Informação, LGPD e Uso Seguro de IA Generativa
department: Segurança da Informação
version: 2.2
updated_at: 2026-02-05
owner: CISO / DPO e Compliance
keywords: seguranca, lgpd, phishing, vazamento, incidente, dados pessoais, classificacao de dados, ia generativa, confidencial, csirt
---

# Política de Segurança da Informação, LGPD e Uso Seguro de IA Generativa (POL-SEC-005)

## 1. Classificação da Informação
Todos os documentos e bases de dados da NexusTech são classificados em quatro níveis:
1. **Público**: materiais institucionais aprovados para divulgação externa.
2. **Interno**: procedimentos operacionais, manuais internos e comunicados corporativos restritos a colaboradores.
3. **Confidencial**: contratos de clientes, código-fonte proprietário, balanços financeiros não publicados e planos estratégicos.
4. **Restrito / Dados Pessoais Sensíveis (LGPD)**: CPF, dados bancários, prontuários de saúde ocupacional, credenciais, chaves de API e segredos criptográficos.

## 2. Proteção contra Phishing e Relato de Incidentes de Segurança
- Nunca clique em links suspeitos nem informe credenciais corporativas fora do domínio oficial `*.nexustech.com.br` ou Microsoft Entra ID. E-mails suspeitos devem ser reportados pelo botão **"Reportar Phishing"** no Outlook ou encaminhados para `csirt@nexustech.com.br`.
- Qualquer suspeita de **vazamento de dados, malware, ransomware, acesso indevido ou perda/roubo de notebook/celular** deve ser comunicada ao **CSIRT (`seguranca@nexustech.com.br` / telefone de plantão 24x7: 0800-777-4099)** no prazo máximo de **2 (duas) horas** a partir da detecção, permitindo contenção imediata e eventual comunicação à ANPD dentro do prazo legal da LGPD.

## 3. Diretrizes para Uso de Inteligência Artificial Generativa
- É **permitido** utilizar apenas plataformas de IA homologadas com contrato corporativo sem treinamento sobre dados de entrada (como o Assistente Interno **CorpAssist AI**, Amazon Bedrock corporativo e instâncias corporativas do Google Gemini / OpenAI Enterprise).
- É **estritamente proibido** inserir dados classificados como **Confidenciais** ou **Restritos (LGPD)** — como CPFs de clientes, chaves de API, senhas, contratos sigilosos ou código-fonte proprietário — em versões públicas/gratuitas de chatbots de IA externos.
- Todo conteúdo gerado por IA para comunicação externa, contratos ou decisões críticas deve passar por revisão humana obrigatória ("Human-in-the-Loop").
