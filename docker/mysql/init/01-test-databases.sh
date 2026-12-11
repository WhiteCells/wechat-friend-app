#!/bin/sh
# 首次创建 MySQL 数据卷时由镜像的 docker-entrypoint 执行（.sql/.sh 均可）。
# 作用：按 compose 中的 MYSQL_* 变量创建测试库并授权给应用账号，
#       供 backend/tests 通过 TEST_DATABASE_URL 连接。
#
# 约定：
# - 只在数据卷为空时执行一次；已有数据卷需重建：docker compose down -v
# - MYSQL_CREATE_TEST_DATABASE=false 时跳过
# - 官方镜像对无执行位的 .sh 会以 source 方式加载，因此这里不写顶层 exit/set -e，
#   全部逻辑放在子 shell 函数里，避免影响 entrypoint 本身
init_test_databases() (
    set -eu

    if [ "${MYSQL_CREATE_TEST_DATABASE:-true}" != "true" ]; then
        echo "init: MYSQL_CREATE_TEST_DATABASE=${MYSQL_CREATE_TEST_DATABASE:-false}, skip test database"
        exit 0
    fi

    app_db="${MYSQL_DATABASE:-activation_service}"
    app_user="${MYSQL_USER:-activation_app}"
    test_db="${MYSQL_DATABASE_TEST:-${app_db}_test}"

    if [ "$test_db" = "$app_db" ]; then
        echo "init: MYSQL_DATABASE_TEST equals MYSQL_DATABASE (${app_db}), skip test database"
        exit 0
    fi

    # 通过 MYSQL_PWD 传密码，避免命令行明文密码告警
    MYSQL_PWD="${MYSQL_ROOT_PASSWORD:?MYSQL_ROOT_PASSWORD is required}" mysql --protocol=socket -uroot <<SQL
CREATE DATABASE IF NOT EXISTS \`${test_db}\`
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;
GRANT ALL PRIVILEGES ON \`${test_db}\`.* TO '${app_user}'@'%';
FLUSH PRIVILEGES;
SQL

    echo "init: test database ${test_db} created and granted to ${app_user}"
)

init_test_databases
