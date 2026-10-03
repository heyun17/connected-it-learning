from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.db.database import Base, engine
from server.models import Category, Glossary, GlossaryLink, RelationType, Tag


def create_schema() -> None:
    Base.metadata.create_all(bind=engine)


def seed_demo_data(db: Session) -> None:
    count = db.scalar(select(func.count()).select_from(Glossary))
    if count and count > 0:
        return

    categories = {
        "환경 / 인터페이스": Category(name="환경 / 인터페이스"),
        "Shell": Category(name="Shell"),
        "입출력 개념": Category(name="입출력 개념"),
        "연결 개념": Category(name="연결 개념"),
    }
    db.add_all(categories.values())

    linux = Tag(name="Linux", tag_kind="domain", description="Linux 학습 영역")
    it = Tag(name="IT", tag_kind="domain", description="IT 기초 학습 영역")
    shell_tag = Tag(name="Shell·Bash", tag_kind="detail", criteria_group="Linux")
    io_tag = Tag(name="입출력", tag_kind="detail", criteria_group="Linux")
    db.add_all([linux, it, shell_tag, io_tag])
    db.flush()

    items = {
        "Terminal": Glossary(
            term="Terminal",
            category=categories["환경 / 인터페이스"],
            full_name=None,
            dictionary_meaning="끝, 종착점, 단말처럼 어떤 흐름의 끝에 위치한 지점을 뜻한다.",
            it_definition="사용자가 Shell과 상호작용할 수 있도록 문자 기반 입출력 화면을 제공하는 인터페이스다.",
            core_content="Terminal 자체가 명령어를 해석하는 것은 아니다. 입력을 Shell에 전달하고 결과를 화면에 표시하는 역할을 한다.",
            common_usage=["Linux CLI 작업", "SSH 접속 후 명령 실행", "개발 도구의 내장 터미널"],
            usage_example=["Windows Terminal에서 PowerShell 또는 WSL Shell 열기"],
            tags=[it, linux],
        ),
        "Shell": Glossary(
            term="Shell",
            category=categories["Shell"],
            full_name=None,
            dictionary_meaning="껍데기, 겉을 둘러싼 층이라는 뜻이다.",
            it_definition="사용자의 명령을 해석해 운영체제 기능이나 프로그램 실행으로 연결하는 명령 해석 환경이다.",
            core_content="Terminal이 입출력 창이라면 Shell은 그 안에서 명령을 해석하는 프로그램이다. Bash, Zsh, PowerShell 등이 Shell의 예다.",
            common_usage=["CLI 명령 해석", "환경 변수와 파이프라인 처리", "Shell script 실행"],
            usage_example=["Bash에서 ls -lah 실행"],
            tags=[it, linux, shell_tag],
        ),
        "Bash": Glossary(
            term="Bash",
            category=categories["Shell"],
            full_name="Bourne Again SHell",
            dictionary_meaning="Bourne Shell을 다시 만든다는 이름에 'born again'이라는 말장난을 결합한 이름이다.",
            it_definition="GNU 프로젝트에서 개발한 Unix 계열 Shell로, Linux에서 매우 널리 사용된다.",
            core_content="명령 실행, 변수, 조건문, 반복문, 리다이렉션, 파이프 등 CLI 작업과 Shell script 기능을 제공한다.",
            common_usage=["Linux 서버 관리", "Shell script", "Docker/Linux 환경의 명령 실행"],
            usage_example=["bash script.sh", "echo $PATH"],
            tags=[linux, shell_tag],
        ),
        "stdout": Glossary(
            term="stdout",
            category=categories["입출력 개념"],
            full_name="Standard Output",
            dictionary_meaning="프로그램이 정상적인 출력 결과를 내보내는 표준 출력 통로를 뜻한다.",
            it_definition="프로세스가 일반 출력 데이터를 내보내는 표준 스트림이며 보통 터미널 화면에 연결된다.",
            core_content="파일 디스크립터 1번이다. 리다이렉션이나 Pipe를 사용하면 화면 대신 파일이나 다른 프로세스로 보낼 수 있다.",
            common_usage=["명령 결과 출력", "리다이렉션", "Pipe 연결"],
            usage_example=["ls > files.txt", "ls | grep .py"],
            tags=[it, linux, io_tag],
        ),
        "Pipe": Glossary(
            term="Pipe",
            category=categories["연결 개념"],
            full_name=None,
            dictionary_meaning="액체나 기체가 흐르는 관처럼 한쪽의 내용을 다른 쪽으로 전달하는 통로를 뜻한다.",
            it_definition="한 프로세스의 출력(stdout)을 다른 프로세스의 입력(stdin)으로 연결하는 IPC 및 Shell 기능이다.",
            core_content="Shell에서 | 기호로 표현한다. 앞 명령의 stdout이 뒤 명령의 stdin으로 이어져 여러 작은 명령을 조합할 수 있다.",
            common_usage=["명령 조합", "출력 필터링", "텍스트 처리 파이프라인"],
            usage_example=["ps aux | grep python", "cat file.txt | grep error"],
            tags=[it, linux, io_tag],
        ),
    }
    db.add_all(items.values())
    db.flush()

    relation_types = {
        "구성": RelationType(name="구성", is_bidirectional=False),
        "종류": RelationType(name="종류", is_bidirectional=False),
        "동작 관련": RelationType(name="동작 관련", is_bidirectional=False),
        "데이터 흐름": RelationType(name="데이터 흐름", is_bidirectional=False),
        "선행 → 후행": RelationType(name="선행 → 후행", is_bidirectional=False),
        "대조 / 짝": RelationType(name="대조 / 짝", is_bidirectional=True),
        "함께 사용": RelationType(name="함께 사용", is_bidirectional=True),
        "관련": RelationType(name="관련", is_bidirectional=True),
    }
    db.add_all(relation_types.values())
    db.flush()

    links = [
        GlossaryLink(
            source_term_id=items["Terminal"].term_id,
            target_term_id=items["Shell"].term_id,
            relation_type_id=relation_types["선행 → 후행"].relation_type_id,
            strength="강함",
            description="Terminal과 Shell의 역할 차이를 먼저 연결해 이해하면 CLI 구조를 구분하기 쉽다.",
        ),
        GlossaryLink(
            source_term_id=items["Bash"].term_id,
            target_term_id=items["Shell"].term_id,
            relation_type_id=relation_types["종류"].relation_type_id,
            strength="강함",
            description="Bash는 Shell의 대표적인 구현 중 하나다.",
        ),
        GlossaryLink(
            source_term_id=items["Bash"].term_id,
            target_term_id=items["stdout"].term_id,
            relation_type_id=relation_types["동작 관련"].relation_type_id,
            strength="보통",
            description="Bash에서 실행한 명령의 일반 출력은 stdout을 통해 전달된다.",
        ),
        GlossaryLink(
            source_term_id=items["stdout"].term_id,
            target_term_id=items["Pipe"].term_id,
            relation_type_id=relation_types["데이터 흐름"].relation_type_id,
            strength="강함",
            description="Pipe는 앞 명령의 stdout을 다음 명령의 입력으로 연결한다.",
        ),
        GlossaryLink(
            source_term_id=items["Shell"].term_id,
            target_term_id=items["Pipe"].term_id,
            relation_type_id=relation_types["함께 사용"].relation_type_id,
            strength="보통",
            description="Pipe는 Shell에서 명령들을 조합할 때 자주 사용한다.",
        ),
    ]
    db.add_all(links)
    db.commit()
