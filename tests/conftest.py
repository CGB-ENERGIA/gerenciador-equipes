"""Trava dos testes: nenhum deles fala com um banco de verdade.

O .env do projeto aponta para a produção. Aqui o endereço é trocado, antes de
qualquer import, por um que não existe: se um módulo escapar da troca de sessão
feita pelos testes, a conexão falha em vez de ler ou gravar na produção.
"""

import os

os.environ["DATABASE_URL"] = "postgresql+psycopg://teste:teste@127.0.0.1:1/sem_banco"
