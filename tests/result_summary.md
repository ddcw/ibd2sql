ibd2sql-v2.5测试结果说明



# 测试说明

glibc-2.17及其之前的版本使用的centos7.9环境测试的, 

glibc-2.28使用的centos8.5环境

命令可参考如下:

```txt
cd tests
python3 test.py /data/mysql_install/mysql-8.0.21-linux-glibc2.12-x86_64.tar.xz --log --md m8.0.21.md
```



# 测试结果汇总

5.x主要是frm无外键信息,ddl部分外键会校验不一致.

5.0,5.1的浮点数精度问题,故数据部分会(非一定)出现不一致的情况.

8.x,9.x,26.x等版本测试均为100%通过(8.0.11-19子分区表无完整sdi信息,故未测).

测试报告见: ibd2sql_v2.x_test_result.tar.gz


# 5.x

5.x中的frm无外键信息,所以DDL校验的时候固定外键部分不一致.

5.0,5.1浮点数有bug (非100%触发),所以存在有浮点数的表数据不一致的可能.

5.6.4开始可以设置innodb_page_size参数(可以设置不同的innodb_page_size参数进行测试)

| mysql版本 | 软件包                                     | 通过率 | 备注             |
| --------- | ------------------------------------------ | ------ | ---------------- |
| 5.0.77    | mysql-5.0.77-linux-x86_64-glibc23.tar.gz   | 98.92% | 浮点数表         |
| 5.0.96    | mysql-5.0.96-linux-x86_64-glibc23.tar.gz   | 98.92% | 浮点数表         |
| 5.1.37    | mysql-5.1.37-linux-x86_64-glibc23.tar.gz   | 93.4%  | 浮点数表和外键表 |
| 5.1.57    | mysql-5.1.57-linux-x86_64-glibc23.tar.gz   | 93.4%  | 浮点数表和外键表 |
| 5.1.73    | mysql-5.1.73-linux-x86_64-glibc23.tar.gz   | 93.4%  | 浮点数表和外键表 |
| 5.5.3     | mysql-5.5.3-m3-linux2.6-x86_64.tar.gz      | 94.69% | 外键表           |
| 5.5.17    | mysql-5.5.17-linux2.6-x86_64.tar.gz        | 94.69% | 外键表           |
| 5.5.37    | mysql-5.5.37-linux2.6-x86_64.tar.gz        | 94.69% | 外键表           |
| 5.5.55    | mysql-5.5.55-linux2.6-x86_64.tar.gz        | 94.69% | 外键表           |
| 5.5.62    | mysql-5.5.62-linux-glibc2.12-x86_64.tar.gz | 94.69% | 外键表           |
| 5.6.3     | mysql-5.6.3-m6-linux2.6-x86_64.tar.gz      | 94.74% | 外键表           |
| 5.6.4     | mysql-5.6.4-m7-linux2.6-x86_64.tar.gz      | 94.74% | 外键表           |
| 5.6.6     | mysql-5.6.6-m9-linux2.6-x86_64.tar.gz      | 94.74% | 外键表           |
| 5.6.27    | mysql-5.6.27-linux-glibc2.5-x86_64.tar.gz  | 94.74% | 外键表           |
| 5.6.37    | mysql-5.6.37-linux-glibc2.12-x86_64.tar.gz | 94.74% | 外键表           |
| 5.6.47    | mysql-5.6.47-linux-glibc2.12-x86_64.tar.gz | 94.74% | 外键表           |
| 5.6.51    | mysql-5.6.51-linux-glibc2.12-x86_64.tar.gz | 94.74% | 外键表           |
| 5.7.13    | mysql-5.7.13-linux-glibc2.5-x86_64.tar.gz  | 95.35% | 外键表           |
| 5.7.23    | mysql-5.7.23-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.27    | mysql-5.7.27-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.28    | mysql-5.7.28-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.29    | mysql-5.7.29-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.30    | mysql-5.7.30-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.31    | mysql-5.7.31-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.32    | mysql-5.7.32-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.33    | mysql-5.7.33-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.34    | mysql-5.7.34-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.35    | mysql-5.7.35-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.36    | mysql-5.7.36-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.37    | mysql-5.7.37-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.38    | mysql-5.7.38-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.39    | mysql-5.7.39-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.40    | mysql-5.7.40-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.41    | mysql-5.7.41-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.42    | mysql-5.7.42-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.43    | mysql-5.7.43-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |
| 5.7.44    | mysql-5.7.44-linux-glibc2.12-x86_64.tar.gz | 95.35% | 外键表           |



# 8.0.x

8.0.19之前子分区没有元数据信息(所以该部分未测试子分区)

| mysql版本 | 软件包 | 通过率 | 备注 |
| --------- | ------ | ------ | ---- |
|     8.0.11      |   mysql-8.0.11-linux-glibc2.12-x86_64.tar.gz     |  100%     | 无子分区 |
|     8.0.12      |   mysql-8.0.12-linux-glibc2.12-x86_64.tar.gz     |  100%     | 无子分区 |
|     8.0.13      |   mysql-8.0.13-linux-glibc2.12-x86_64.tar.gz     |  100%     | 无子分区 |
|     8.0.14      |   mysql-8.0.14-linux-glibc2.12-x86_64.tar.gz     |  100%     | 无子分区 |
|     8.0.15      |   mysql-8.0.15-linux-glibc2.12-x86_64.tar.gz     |  100%     | 无子分区 |
|     8.0.16      |   mysql-8.0.16-linux-glibc2.12-x86_64.tar.gz     |  100%     | 无子分区 |
|     8.0.17      |   mysql-8.0.17-linux-glibc2.12-x86_64.tar.gz     |  100%     | 无子分区 |
|     8.0.18      |   mysql-8.0.18-linux-glibc2.12-x86_64.tar.gz     |  100%     | 无子分区 |
|     8.0.19      |   mysql-8.0.19-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.20      |   mysql-8.0.20-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.21      |   mysql-8.0.21-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.23      |   mysql-8.0.23-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.24      |   mysql-8.0.24-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.25      |   mysql-8.0.25-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.26      |   mysql-8.0.26-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.27      |   mysql-8.0.27-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.28      |   mysql-8.0.28-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.30      |   mysql-8.0.30-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.31      |   mysql-8.0.31-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.32      |   mysql-8.0.32-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.33      |   mysql-8.0.33-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.34      |   mysql-8.0.34-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.35      |   mysql-8.0.35-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.36      |   mysql-8.0.36-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.37      |   mysql-8.0.37-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.39      |   mysql-8.0.39-linux-glibc2.12-x86_64.tar.gz     |  100%     |      |
|     8.0.40      |   mysql-8.0.40-linux-glibc2.17-x86_64.tar.xz     |  100%     |      |
|     8.0.41      |   mysql-8.0.41-linux-glibc2.17-x86_64.tar.xz     |  100%     |      |
|     8.0.42      |   mysql-8.0.42-linux-glibc2.17-x86_64.tar.xz     |  100%     |      |
|     8.0.43      |   mysql-8.0.43-linux-glibc2.17-x86_64.tar.xz     |  100%     |      |
|     8.0.45      |   mysql-8.0.45-linux-glibc2.17-x86_64.tar.xz     |  100%     |      |
|     8.0.46      |   mysql-8.0.46-linux-glibc2.17-x86_64.tar.xz     |  100%     |      |

# 8.x

| mysql版本 | 软件包                                    | 通过率 | 备注 |
| --------- | ----------------------------------------- | ------ | ---- |
| 8.1.0     | mysql-8.1.0-linux-glibc2.17-x86_64.tar.xz | 100%   |      |
| 8.2.0     | mysql-8.2.0-linux-glibc2.17-x86_64.tar.xz | 100%   |      |
| 8.3.0     | mysql-8.4.0-linux-glibc2.17-x86_64.tar.xz | 100%   |      |
| 8.4.0     | mysql-8.4.0-linux-glibc2.17-x86_64.tar.xz | 100%   |      |


# 8.4.x

8.4.11及其之后没有glibc-2.17的二进制包了

| mysql版本 | 软件包 | 通过率 | 备注 |
| --------- | ------ | ------ | ---- |
| 8.4.2     |   mysql-8.4.2-linux-glibc2.17-x86_64.tar.xz     |    100%    |      |
| 8.4.3     |   mysql-8.4.3-linux-glibc2.17-x86_64.tar.xz     |    100%    |      |
| 8.4.4     |   mysql-8.4.4-linux-glibc2.17-x86_64.tar.xz     |    100%    |      |
| 8.4.5     |   mysql-8.4.5-linux-glibc2.17-x86_64.tar.xz     |    100%    |      |
| 8.4.6     |   mysql-8.4.6-linux-glibc2.17-x86_64.tar.xz     |    100%    |      |
| 8.4.7     |   mysql-8.4.7-linux-glibc2.17-x86_64.tar.xz     |    100%    |      |
| 8.4.8     |   mysql-8.4.8-linux-glibc2.17-x86_64.tar.xz     |    100%    |      |
| 8.4.9     |   mysql-8.4.9-linux-glibc2.17-x86_64.tar.xz     |    100%    |      |
| 8.4.10    |   mysql-8.4.10-linux-glibc2.17-x86_64.tar.xz     |   100%     |      |
| 8.4.11 | mysql-8.4.11-linux-glibc2.28-x86_64.tar.xz | 100% | |
| 8.4.13 | mysql-8.4.13-linux-glibc2.28-x86_64.tar.xz | 100% | |



# 9.x

| mysql版本 | 软件包 | 通过率 | 备注 |
| --------- | ------ | ------ | ---- |
|     9.0.1      |    mysql-9.0.1-linux-glibc2.28-x86_64.tar.xz    |   100%    |      |
|     9.1.0      |    mysql-9.1.0-linux-glibc2.28-x86_64.tar.xz    |   100%    |      |
|     9.2.0      |    mysql-9.2.0-linux-glibc2.28-x86_64.tar.xz    |   100%    |      |
|     9.3.0      |    mysql-9.3.0-linux-glibc2.28-x86_64.tar.xz    |   100%    |      |
|     9.4.0      |    mysql-9.4.0-linux-glibc2.28-x86_64.tar.xz    |   100%    |      |
|     9.5.0      |    mysql-9.5.0-linux-glibc2.28-x86_64.tar.xz    |   100%    |      |
|     9.6.0      |    mysql-9.6.0-linux-glibc2.28-x86_64.tar.xz    |   100%    |      |


# 9.7.x

| mysql版本 | 软件包                                    | 通过率 | 备注 |
| --------- | ----------------------------------------- | ------ | ---- |
| 9.7.0     | mysql-9.7.0-linux-glibc2.28-x86_64.tar.xz | 100%   |      |
| 9.7.1     | mysql-9.7.1-linux-glibc2.28-x86_64.tar.xz | 100%   |      |
| 9.7.2     | mysql-9.7.2-linux-glibc2.28-x86_64.tar.xz | 100%   |      |
| 9.7.4     | mysql-9.7.4-linux-glibc2.28-x86_64.tar.xz | 100%   |      |

# 26.x
| mysql版本 | 软件包                                      | 通过率 | 备注 |
| --------- | ------------------------------------------- | ------ | ---- |
| 26.7.0    | mysql-26.7.0-linux-glibc2.28-x86_64.tar.xz  | 100%   |      |
| 26.10.0   | mysql-26.10.0-linux-glibc2.28-x86_64.tar.xz | 100%   |      |

