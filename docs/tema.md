# Documentação do Tema e Protótipos — ProgressoFit

## 1. Ideia do Sistema
O **ProgressoFit** é um sistema web desenvolvido para auxiliar praticantes de atividades físicas no acompanhamento inteligente e contínuo da sua evolução corporal e rotina de treinos. A plataforma permite centralizar o registo de medições físicas, visualização de dados de progresso e acesso a planos de treino e nutrição devidamente geridos por profissionais da área.

O objetivo principal é substituir o acompanhamento informal e descentralizado por uma interface moderna, acessível e intuitiva, promovendo a consistência dos utilizadores através da visualização clara dos seus resultados ao longo do tempo.

---

## 2. Perfis de Usuário
O tipo de conta (Aluno ou Especialista) é escolhido no cadastro, e cada perfil vê só o que está no diagrama de casos de uso do PDS.

* **Aluno (Praticante):** registra medições corporais (peso, altura, % de gordura e circunferências), acompanha a evolução em gráfico e histórico, monta suas fichas de treino e solicita planos alimentares, que só aparecem depois de aprovados por um especialista verificado.
* **Especialista (Nutricionista, Educador Físico ou Médico do Esporte):** envia o registro profissional e o documento para verificação. Depois de verificado pelo administrador, revisa (aprova, ajusta ou rejeita) os planos alimentares que os alunos enviam para ele.
* **Administrador:** usa o painel do Django (`/admin`) para analisar o documento dos especialistas e mudar o status para Verificado ou Rejeitado.

---

## 3. Arquitetura de Layout e Design
* **Estrutura Base:** Barra de navegação (`navbar`) fixa no topo, área central delimitada (`container`) para exibição do conteúdo principal e rodapé (`footer`) informativo.
* **Tema Visual:** Interface em Modo Escuro (`Dark Theme`) para maior conforto visual, utilizando fundos escuros (`#0f1115` e `#1a1d24`), texto claro (`#e8e8e8`) e cor verde de destaque (`#22c55e`) para botões de ação e identidade visual.

---

## 4. Mapeamento das Telas Principais
1. **Entrar, Criar conta e Recuperar senha (`registration/login.html`, `cadastro.html`, `confirmar_email.html`, `registration/password_reset_*.html`):** telas de acesso, com cabeçalho simples e o botão "olhinho" nos campos de senha. Sem login, qualquer endereço leva para a tela de Entrar.
2. **Início (`home.html` / `home_especialista.html`):** o aluno vê os atalhos para medições, treinos e nutrição; o especialista vê a situação da verificação e quantos planos estão esperando revisão.
3. **Perfil e Edição (`perfil.html` / `perfil_editar.html` / `registration/password_change_*.html`):** dados reais do usuário, foto de perfil, nível de conhecimento corporal (aluno), alterar senha e exclusão da conta.
   **Perfil de outro usuário (`perfil_publico.html`):** só leitura; abre para perfis públicos ou para o especialista que revisa um plano do aluno.
4. **Registrar Medição (`registrar.html`):** formulário que já vem preenchido com a última medição e com o nível de conhecimento atual, que fica registrado na medição.
5. **Evolução Corporal (`lista.html` / `detalhe.html`):** indicadores, gráfico, histórico paginado e detalhe da medição, com opção de excluir.
6. **Treinos (`treinos.html` / `treino_form.html`):** fichas de treino do aluno, com criar, editar e excluir, e o botão "Gerar treino sugerido" (ficha escolhida pelo nível e pelas métricas).
7. **Nutrição (`nutricao.html`):** pedido de plano alimentar e lista dos planos, com a observação do especialista nos aprovados.
8. **Verificação (`verificacao.html`):** envio do registro profissional e do documento, com a situação do pedido.
9. **Painel de validações e Revisão (`validacoes.html` / `revisar.html`):** só para especialista verificado; planos filtrados por status e decisão de aprovar, ajustar ou rejeitar.
10. **Páginas de erro (`404.html`, `403_csrf.html`, `500.html`):** mensagens no visual do sistema em vez das páginas padrão do Django.

---

## 5. Protótipos Visuais das Interfaces

### Página Inicial (Home)
![Home](prototipos/home.png)

### Registo de Métricas Corporais
![Registrar Metrica](prototipos/registrar.png)

### Evolução Corporal e Histórico
![Evolução](prototipos/evolucao.png)

### Plano Alimentar e Nutrição
![Nutrição](prototipos/nutricao.png)