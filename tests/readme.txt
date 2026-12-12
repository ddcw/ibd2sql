本文档为ibd2sql测试模块使用方式

# 测试逻辑
0. 安装mysql(可选): mminstall.py
1. 连接数据库并准备测试数据: minipymysql2.py mmtable.py mmdata.py
2. 解析数据并导入原实例其它数据库: test.py
4. 校验数据一致性: mmcompare.py
5. 输出报告: mmutils.py

# 使用
使用现有数据库进行测试
python3 test.py -h127.0.0.1 -uroot -P5096 -p123456
python3 test.py -h127.0.0.1 -uroot -P5096 -p123456 --log
python3 test.py -h127.0.0.1 -uroot -P5096 -p123456 --log --html
python3 test.py -h127.0.0.1 -uroot -P5096 -p123456 --log --md
python3 test.py -h127.0.0.1 -uroot -P5096 -p123456 --log --html --md

指定软件包安装mysql并测试
python3 test.py xxx.tar.gz
python3 test.py http://xxx/xx.tar.gz
python3 test.py xxx.tar.gz --page-size=8192
python3 test.py xxx.tar.gz --page-size=8192 --log --md test.md


# 说明
5.0等老版本的浮点数存在精度问题
5.x版本的frm不记录外键信息, 所以该版本ddl校验部分始终存在外键不一致的情况
8.0.19之前子分区表sdi不完整,故不测
5.6.4之前无innodb_page_size参数
目前测试了上100个mysql版本,除了上诉几点外,都是100%通过的. 测试报告放在ibd2sql_v2.x_test_result.tar.gz

